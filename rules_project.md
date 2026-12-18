# Правила разработки и структура проекта

Это микросервис приёма резюме и требований (Upload Service) экосистемы обработки резюме.
Он принимает требования/резюме текстом и файлами, извлекает текст из документов,
проверяет владение сущностями, управляет заявками на обработку, публикует доменные
события в Kafka и потребляет события пользователей из auth service.

Стек: **Python 3.13, FastAPI, SQLAlchemy 2.0 (asyncpg), Pydantic v2, Unit of Work,
Alembic, Redis (rate limiting, краткосрочные блокировки), Kafka / aiokafka
(событийно-ориентированная архитектура), PyMuPDF, python-docx,
Pytest (pytest-asyncio)**.

---

## 1. Архитектура и структура модулей

Код разделён на изолированные доменные модули в `src/modules`.
Каждый доменный модуль обязан следовать строгой структуре файлов:

| Файл | Назначение и ответственность |
| :--- | :--- |
| `models.py` | SQLAlchemy ORM модели таблиц (SQLAlchemy 2.0 `Mapped`, `mapped_column`) |
| `models_dto.py` | Pydantic схемы: запросы, ответы, внутренние DTO, события |
| `repository.py` | Слой доступа к данным: формирование и исполнение SQL-запросов |
| `service.py` | Бизнес-логика, оркестрация, транзакции через UoW, работа с outbox |
| `depends.py` | FastAPI Depends-фабрики внедрения зависимостей |
| `views.py` | FastAPI роутеры эндпоинтов (`APIRouter`) |
| `exception.py` | Кастомные исключения доменной области |

Дополнительные слои и инфраструктурные модули:

- `src/core/` — конфигурация (`config/`), подключение к БД (`database/`),
  rate-limiting (`rate_limit.py`).
- `src/modules/base/` — базовые классы: `BaseRepository`, `ORMDTO`,
  `PaginatedResponse`, `IUnitOfWork`, `SqlAlchemyUnitOfWork`, `ServiceException`,
  `RepositoryException`, `InfrastructureException`.
- `src/modules/api/` — фабрика приложения `init_fastapi_app()` (`app.py`),
  lifespan и централизованные обработчики ошибок (`exception_handler.py`).
- `src/modules/auth/` — проверка access-токенов, выпущенных auth service.
- `src/modules/users/` — локальная проекция пользователей, синхронизируемая
  событием `user.created`.
- `src/modules/check_permission/` — проверка владения ресурсом (`ensure_owner`)
  и доменное исключение `PermissionDenied`.
- `src/modules/documents/` — извлечение текста из `.txt`, `.docx`, `.pdf`.
- `src/modules/events/` — Kafka producer/consumer, transactional outbox,
  идемпотентный inbox (`processed_messages`), DLQ, topic manager, admin client.
- `src/modules/health/` — liveness/readiness-проверки.
- `src/modules/legacy/` — deprecated-алиасы старых маршрутов и их Response DTO.
- `src/modules/db_models/` — единая точка экспорта ORM-моделей для Alembic.
- `src/migrations/` — Alembic.
- `src/tools/` — создание/дроп схемы, логирование.

---

## 2. Паттерн Unit of Work (Единица работы)

В проекте используется паттерн **Unit of Work (UoW)** для управления жизненным
циклом транзакций БД и изоляции бизнес-логики от конкретной ORM/сессии.

1. **Интерфейс `IUnitOfWork`** определён в `src/modules/base/unit_of_work.py`.
   Он предоставляет свойства доступа к репозиториям:
   `uow.users`, `uow.requirements`, `uow.resumes`, `uow.processing`,
   `uow.outbox`, `uow.processed_messages`.
2. **Контекстный менеджер** (`async with uow:`):
   - при входе открывается сессия БД (если не передана внешняя) и
     инициализируются репозитории;
   - при успешном завершении вызывается `commit()`;
   - при возникновении необработанного исключения выполняется `rollback()`;
   - если сессия была создана самим UoW, она закрывается в `__aexit__`.
3. **Методы**: `await uow.commit()`, `await uow.rollback()`,
   `await uow.refresh(instance)`, `await uow.flush()`.

Правила использования UoW в сервисах:

- Сервисы получают Unit of Work через Dependency Injection: `uow: IUnitOfWork`.
- **Запрещено** внедрять сырую `AsyncSession` в сервисы бизнес-логики — всё
  взаимодействие с хранилищем идёт через `uow.<domain_repo>`.
- **Запрещено** коммитить транзакции внутри репозиториев (`repository.py`).
  Репозиторий только готовит и исполняет запросы (`select`, `add`, `delete`,
  `update`). Фиксация — ответственность сервиса или контекстного менеджера UoW.
- Сервис может явно вызывать `await self.uow.commit()` для читаемости и контроля
  границы транзакции; повторный commit в `__aexit__` безопасен.
- Внедрение в эндпоинты: `uow: IUnitOfWork = Depends(get_uow)`.

Пример:

```python
requirement = self.uow.requirements.add(create_dto)
await self.uow.flush()
self.uow.outbox.add_event(topic=..., payload=..., key=str(user_id))
await self.uow.commit()
```

---

## 3. Правила написания слоёв

### 3.1. ORM-модели (`models.py`)

- Наследуются от `Base` (из `src.core.database.database`).
- Современный синтаксис SQLAlchemy 2.0: `Mapped[...] = mapped_column(...)`.
- Поля дат: `DateTime(timezone=True)`, значения по умолчанию
  `server_default=func.now()`; `updated_at` — `onupdate=func.now()`.
- Связи: `relationship("TargetModel", back_populates="...")`.
  В async-коде нельзя полагаться на ленивую загрузку: стратегию загрузки
  (`selectinload`, `joinedload`) выбирать явно в репозитории.
- Для внешних ключей дочерних сущностей используется `ondelete="RESTRICT"`:
  каскадное удаление выполняется явно в сервисе, а не БД/ORM.
- Enum-поля: `Enum(..., native_enum=False, values_callable=...)`, если не
  требуется нативный PostgreSQL-enum.
- **Обязательно** регистрировать каждую новую модель в
  `src/modules/db_models/__init__.py` и добавлять её имя в `__all__`.

### 3.2. DTO и схемы Pydantic (`models_dto.py`)

- DTO, маппящиеся из ORM-моделей, наследуются от `ORMDTO`
  (`src.modules.base.orm_dto`), где включён `ConfigDict(from_attributes=True)`.
- Входные DTO наследуются от `BaseModel`.
- Именование:
  - `<Entity>DTO` — внутренняя доменная сущность;
  - `<Action><Entity>RequestDTO` — входные параметры;
  - `<Entity>ResponseDTO` — ответ клиенту;
  - `<Entity>DeletedEvent`, `<Entity>CreatedEvent` — события Kafka.
- Маппинг ORM → DTO строго через `ModelDTO.model_validate(orm_obj)`.
- Сложная валидация — через `@model_validator(mode="after")` и
  `@field_validator`. Базовые ограничения длины — через `Field(min_length=...)`;
  лимиты из конфигурации проверяются в сервисе.
- Списки возвращаются в едином формате `PaginatedResponse[T]`
  (`items`, `total`, `skip`, `limit`).
- Pydantic v2: использовать `model_validate`, `model_dump(mode="json")`,
  а не устаревшие `from_orm`, `.dict()`, `.json()`.

### 3.3. Репозитории (`repository.py`)

- Наследуются от `BaseRepository` (`src.modules.base.repository_model`),
  в `__init__` вызывают `super().__init__(session=session, model=ModelClass)`.
- Содержат только методы доступа к данным: `select`, `update`, `delete`,
  `self.add()`. Бизнес-логики быть не должно.
- Возвращают ORM-объекты, списки ORM-объектов или `None`/числа.
- **Запрещено** управлять транзакциями: `session.commit()`, `session.rollback()`
  внутри репозитория запрещены.
- Запросы списков всегда фильтруются по `user_id` для соблюдения изоляции
  пользователей; сортировка — `created_at desc`, затем PK `desc`.
- `OutboxRepository.get_pending_batch` использует
  `with_for_update(skip_locked=True)` — это инфраструктурная особенность outbox.

### 3.4. Сервисы (`service.py`)

- Принимают зависимости через `__init__`: `uow: IUnitOfWork`, `config: Config`,
  при необходимости `document_service`, `cache_service`.
- Управляют транзакциями БД через `await self.uow.commit()` / `rollback()`.
- Возвращают строго Pydantic DTO (или `None`), преобразуя ORM через
  `.model_validate()`.
- При доменных ошибках выбрасывают кастомные исключения модуля или
  `ServiceException`.
- **Всегда** передают `user_id` из `current_user` (JWT), а не из тела запроса.
- Для создания/удаления сущностей **обязательно** добавляют событие в outbox
  в той же транзакции, что и изменение данных.
- Прямая публикация в Kafka из доменного сервиса запрещена: только outbox.
- Перед удалением проверяют наличие сущностей и владение; удаляют в порядке
  зависимостей: `processing → resumes → requirements`.
- События удаления: при каскадном удалении публикуется **одно** итоговое
  событие (`requirement.deleted` / `resume.deleted`), без промежуточных.

### 3.5. Внедрение зависимостей (`depends.py`)

- Фабричные функции с префиксом `get_...`:
  `get_<domain>_service(uow=Depends(get_uow), config=Depends(get_config), ...)`.
- Аутентификация: `get_current_user(token=Depends(oauth2_scheme), ...) -> UserDTO`.
- Конфигурация внедряется через `Depends(get_config)`; Redis — `get_redis`;
  session factory — `get_session_factory`; Kafka producer — `get_event_producer`.
- Ручная сборка графа зависимостей инкапсулируется в `depends.py`.
- Экземпляры репозиториев не создаются во view: это делает UoW.

### 3.6. Контроллеры и роутеры (`views.py`)

- `router = APIRouter(prefix="/<domain>", tags=["<Domain>"])`.
- Все эндпоинты асинхронные: `async def`.
- Внедрение сервисов — строго через `Depends(...)`.
- В декораторах обязательны `response_model` и `status_code`.
- Внутри эндпоинтов запрещена прямая работа с БД, сессиями и ORM — только
  вызовы методов сервиса.
- Аутентификация: `current_user: UserDTO = Depends(get_current_user)`.
- В теле запроса/ответа не должно быть `user_id` — он берётся из JWT.
- Создание ресурсов возвращает `201`, старт обработки — `202`,
  удаление/чтение — `200`.
- **Обязательно** подключать роутер в `src/modules/api/app.py`
  внутри `_include_routers()`.
- Для rate-limited эндпоинтов добавлять параметр `request: Request` и
  декоратор `@limiter.limit(...)`.
- Legacy-маршруты (`src/modules/legacy/views.py`) — только тонкие обёртки над
  доменными сервисами. Они обязаны возвращать прежние статусы/поля ответа,
  помечаться `deprecated=True`, не содержать бизнес-логики и не расширяться
  новым функционалом. Новые возможности добавляются только в RESTful-маршруты.

### 3.7. Исключения (`exception.py` и `exception_handler.py`)

- Доменные исключения сервисов наследуются от `ServiceException`;
  общие — от базовых классов в `src.modules.base.exception`.
- Инфраструктурные исключения (`EventPublishError`, `EventConsumeError`)
  наследуются от `InfrastructureException`.
- Контроллеры не оборачивают сервисы в `try/except` для ручного выброса
  `HTTPException`. Все исключения маппятся централизованно в
  `src/modules/api/exception_handler.py`:
  - `400 Bad Request`: `ValidationError`, пустой/повреждённый файл.
  - `401 Unauthorized`: `InvalidJWTToken`, `InvalidCredentials`.
  - `403 Forbidden`: `PermissionDenied` (чужой ресурс).
  - `404 Not Found`: `NotFoundData` и наследники
    (`RequirementNotFound`, `ResumeNotFound`, `ProcessingNotFound`,
    `UserNotFound`).
  - `409 Conflict`: `DataAlreadyExists`, `IntegrityError`.
  - `413 Payload Too Large`: `ContentTooLong`, `FileTooLarge`.
  - `415 Unsupported Media Type`: `InvalidFileFormat`.
  - `422 Unprocessable Entity`: `RequestValidationError` (с маскированием
    чувствительных полей).
  - `429 Too Many Requests`: `ProcessingBlocked`, `ProcessingLimitExceeded`,
    `RateLimitExceeded`.
  - `500 Internal Server Error`: необработанные `ServiceException`/`Exception`
    с логированием трейса и без утечки деталей.
- Доменные исключения должны содержать понятное `default_message`.

### 3.8. Работа с файлами (`documents`)

- Взаимодействие с файлами — строго через `DocumentService`.
- Проверка расширения по `config.uploads.allowed_extensions` и размера по
  `config.uploads.max_file_size_bytes`; хардкод форматов/лимитов запрещён.
- Парсинг PDF/DOCX выполняется в `asyncio.to_thread`, чтобы не блокировать
  event loop.
- Пустой файл/пустой извлечённый текст → `EmptyFile` (400),
  повреждённый файл → `CorruptedFile` (400), неподдерживаемый формат →
  `InvalidFileFormat` (415), превышение размера → `FileTooLarge` (413).
- Для DOCX извлекаются параграфы и таблицы; для PDF — текст по страницам;
  TXT декодируется как UTF-8 (включая BOM) с fallback на cp1251.
- Сервисы requirements/resumes работают с уже извлечённым текстом и проверяют
  лимиты `max_requirement_chars` / `max_resume_chars`.

### 3.9. События, Outbox, Inbox, DLQ (`events`)

- Доменные события описываются Pydantic-моделями в
  `src/modules/events/models_dto.py`.
- Имена топиков берутся только из `config.kafka`, литералы в коде запрещены.
- Публикация исходящих событий — только через `uow.outbox.add_event(...)`
  в транзакции изменения данных. Payload сериализуется
  `event.model_dump(mode="json")`.
- Ключ события — `user_id` (строкой), чтобы сохранять порядок в партиции.
- `OutboxDispatcherService` публикует пачку событий, обновляет `attempts`,
  `available_at`, `last_error`, статусы `pending/published/failed`.
- Гарантия доставки — at-least-once; idempotency обеспечивается consumer'ом.
- Входящие сообщения обрабатываются с ручным commit offset:
  1. проверка/запись `processed_messages` в той же транзакции, что и доменное
     изменение;
  2. commit БД;
  3. commit offset.
- Повторная доставка одного `topic:partition:offset` не должна повторять
  доменный эффект.
- Ошибки обработчика ретраятся с backoff; после `KAFKA_CONSUMER_MAX_RETRIES`
  сообщение уходит в `config.kafka.dead_letter`, затем offset коммитится.
  Если DLQ недоступна, offset не коммитится и consumer переподключается.
- Producer пробрасывает ошибку публикации (не «проглатывает»), чтобы outbox
  мог повторить отправку. Producer использует `acks="all"` и
  `enable_idempotence=True`.
- Payload создающих/удаляющих событий должен оставаться совместимым с
  контрактами других сервисов экосистемы.

### 3.10. Аутентификация (`auth`)

- Сервис **не выпускает** токены и не хранит пароли; он только проверяет
  access-токены, выпущенные auth service.
- Проверка: `python-jose`, `HS256`, `SECRET_KEY` и `ALGORITHM` из конфигурации
  (должны совпадать с auth service), обязательная проверка `exp`.
- `sub` access-токена — это `user_id`. После декодирования пользователь ищется
  в локальной проекции `users`.
- Невалидный/просроченный токен или отсутствующий в проекции пользователь →
  `401`.
- Сырые JWT и секреты запрещено логировать.

### 3.11. Проверка прав (`check_permission`)

- Авторизация в этом сервисе — **ownership-based**: пользователь может
  читать/удалять только свои требования, резюме и обработки, а также
  запускать обработку только по своему резюме.
- Проверка выполняется в сервисе через `ensure_owner(entity.user_id, user_id)`
  из `src/modules/check_permission/depends.py`.
- При несовпадении владельца выбрасывается `PermissionDenied` → `403`.
- Списки фильтруются по `user_id` в репозитории; чужие данные не должны
  попадать в выборку.
- Для bulk-операций проверяются все найденные сущности; при наличии чужой
  сущности операция отклоняется целиком.

### 3.12. Обработка и лимиты (`processing`)

- Лимит одновременно активных обработок — `config.uploads.max_active_processing`.
- Проверка лимита конкурентно-безопасна: в начале транзакции строка
  пользователя блокируется `uow.users.get_for_update(user_id)`, затем
  считается количество его заявок в БД. Счётчики в Redis для квоты не
  используются.
- При превышении лимита: `ProcessingLimitExceeded` → `429`, а также
  устанавливается краткосрочная Redis-блокировка.
- Пока Redis-ключ блокировки существует, новые запуски отклоняются с
  `ProcessingBlocked` → `429`.
- После успешного создания заявки в outbox добавляется
  `processing.requested` с текстами резюме и требования.

### 3.13. Health-check (`health`)

- `/health` — liveness, не обращается к внешним сервисам.
- `/ready` проверяет PostgreSQL и Redis; при их недоступности возвращает `503`.
- Kafka **не блокирует** readiness: при недоступности Kafka события
  сохраняются в outbox и доставляются после восстановления. Статус Kafka
  возвращается информативно (`connected`/`unavailable`/`disabled`).
- В `PROD`/`PRODUCTION` Swagger/OpenAPI отключаются.

---

## 4. Общий кодстайл и соглашения

1. **Типизация**: строгая статическая типизация аргументов и возвращаемых
   значений (`def func(...) -> Type:`).
2. **Асинхронность**: весь I/O-стек (PostgreSQL через asyncpg, Redis через
   redis.asyncio, Kafka через aiokafka, файлы — через `asyncio.to_thread`)
   строго асинхронный.
3. **Pydantic v2**: `model_validate()` вместо `from_orm()`, `model_dump()`
   вместо `dict()`.
4. **Конфигурация**: настройки инициализируются в `src.core.config`
   (`create_config()`), переменные окружения парсятся методами `build()`.
   Доступ в слоях — через внедрённый объект `config: Config`, без
   `os.environ` в сервисах/репозиториях.
5. **Даты**: все временные метки в UTC: `datetime.now(UTC)`,
   `DateTime(timezone=True)`.
6. **Санитизация логов**: запрещено логировать пароли, секретные ключи,
   сырые JWT, чувствительные поля запросов; обработчик `RequestValidationError`
   маскирует поля с `password/secret/token/cred`.
7. **Пути**: файловые пути и директории логов берутся из `config.paths`;
   хардкод абсолютных путей запрещён.
8. **Секреты**: `.env` и `.test.env` не коммитятся; в репозитории только
   `.env.example`.
9. **Запрещено** использовать `print` для логирования; только `logging`.

---

## 5. Миграции БД (Alembic)

1. Регистрация моделей происходит в `src/modules/db_models/__init__.py`.
2. Новая ревизия: `alembic revision --autogenerate -m "описание_миграции"`.
3. Применение: `alembic upgrade head`.
4. Откат: `alembic downgrade -1`.
5. Проверка отсутствия drift между моделями и миграциями:
   `alembic check` (обязательный шаг CI).
6. Схема развивается только миграциями; `create_all` используется для
   тестовой БД и локальной инициализации.
7. Начальная миграция `0001_initial_upload_schema` рассчитана на пустую схему;
   legacy-базу перед переходом нужно пересоздать.

---

## 6. Правила написания тестов (`tests/`)

- Фреймворк: `pytest`, `pytest-asyncio` (`asyncio_mode = auto`;
  при необходимости допустим маркер `@pytest.mark.asyncio`).
- Структура тестов зеркалит `src/modules`:
  - `fixtures/models_dto.py` — DTO для генерации фикстур
    (`Create<Entity>FixtureDTO`) с опциональными полями;
  - `fixtures/factory.py` — создание сущности в БД;
  - `fixtures/fixtures.py` — pytest-фикстура-фабрика;
  - `test_views_<domain>.py` / `test_service_<domain>.py`.
- Общие фикстуры и фабрики экспортируются через `tests/fixturs/__init__.py`
  и подключаются в `tests/conftest.py`.
- **Изоляция**:
  - автоматическая очистка БД перед каждым тестом в порядке FK:
    `Processing → Resume → Requirement → OutboxMessage → ProcessedMessage → User`;
  - автоматическая очистка Redis (`flushall`);
  - каждый тест получает отдельные engine/session factory/Redis/producer.
- **Подмена инфраструктуры**:
  - `KafkaTestProducer` — in-memory producer, сохраняет `topic/value/key/headers`;
  - `FakeKafkaMessage` — запись с `topic/partition/offset/key/value`;
  - `FakeAdminClient` — заглушка Kafka Admin;
  - `fakeredis` вместо реального Redis.
- **Валидация контракта ответов через DTO**: при успешном ответе данные
  обязательно валидируются через соответствующую Response DTO
  (`<Entity>ResponseDTO.model_validate(response.json())`), для списков —
  `PaginatedResponse[T]`.
- Для сравнения словарей/моделей используется хелпер
  `comparison_models(Expected, Actual, keys_not_checked=[...])` из
  `tests.helpers.functions`.
- Тесты не должны требовать запущенных Kafka/Redis; нужен только PostgreSQL.
- Для обработчиков API используется `client_for_tests` (httpx `AsyncClient`
  поверх ASGI), с переопределением `get_uow`, `get_config`, `get_redis`,
  `get_event_producer`, `get_session_factory`, `get_db`.
- В тестах нельзя использовать основную (не тестовую) БД: `MODE=TEST`
  и `.test.env` обязательны.
- Критичные сценарии покрываются отдельно: outbox, ретраи, DLQ,
  идемпотентность consumer, ownership, лимиты, конкурентный запуск обработок.

---

## 7. Чек-лист при добавлении новой функциональности

1. Добавить/обновить ORM-модель и зарегистрировать её в `db_models`.
2. Добавить DTO с корректным именованием и валидацией.
3. Реализовать методы репозитория без `commit`.
4. Реализовать бизнес-логику в сервисе через `uow`, при мутациях — outbox.
5. Описать зависимости в `depends.py`.
6. Добавить эндпоинт с `response_model`, `status_code`,
   `get_current_user` и ownership-проверкой.
7. Подключить роутер в `app.py`.
8. Зарегистрировать доменные исключения в `exception_handler.py`.
9. Создать Alembic-миграцию и прогнать `alembic check`.
10. Добавить тесты: happy path, ошибки, права, события, граничные случаи.
