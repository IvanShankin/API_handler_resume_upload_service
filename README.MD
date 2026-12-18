# Upload Service — микросервис приёма резюме и требований

Асинхронный микросервис экосистемы обработки резюме. Принимает требования и резюме
текстом или файлом, извлекает текст из документов, проверяет права владения,
управляет заявками на обработку, публикует доменные события в Kafka и
синхронизирует пользователей из auth service.

Проект переписан с legacy-структуры (`api → service → repository`) на модульную
архитектуру с Unit of Work, transactional outbox, идемпотентным Kafka-consumer,
Alembic-миграциями и полноценным тестовым покрытием.

---

## Архитектура

```mermaid
flowchart LR
    Client[HTTP Client] --> API[FastAPI Views]
    API --> Services[Domain Services]
    Services --> UoW[Unit of Work]
    UoW --> Repos[Repositories]
    Repos --> PG[(PostgreSQL)]
    Services -->|enqueue в той же транзакции| Outbox[(outbox_messages)]
    OutboxWorker[Outbox Worker] --> Outbox
    OutboxWorker --> Kafka[(Kafka)]
    Kafka --> Consumer[Kafka Consumer]
    Consumer --> Inbox[(processed_messages)]
    Consumer --> UsersService[UsersService]
    UsersService --> PG
    Services --> Redis[(Redis: rate limit, block)]
```

Структура:

```text
src/
├── core/
│   ├── config/              # конфигурация из ENV, пути, Kafka-топики, лимиты
│   ├── database/            # Base, get_db, create_database
│   └── rate_limit.py        # SlowAPI limiter
├── modules/
│   ├── api/                 # init_fastapi_app, lifespan, exception_handler
│   ├── auth/                # проверка JWT, выпущенного auth service
│   ├── base/                # BaseRepository, ORMDTO, UoW, базовые исключения
│   ├── check_permission/    # ownership-проверки (ensure_owner)
│   ├── db_models/           # реестр ORM-моделей для Alembic
│   ├── documents/           # извлечение текста из txt / docx / pdf
│   ├── events/              # Kafka producer/consumer, outbox, inbox, DLQ
│   ├── health/              # /health и /ready
│   ├── legacy/              # deprecated-алиасы старых маршрутов
│   ├── processing/          # заявки на обработку, лимиты, Redis-блокировка
│   ├── requirements/        # требования
│   ├── resumes/             # резюме
│   └── users/               # проекция пользователей из user.created
├── migrations/              # Alembic
├── tools/                   # логирование, создание/дроп схемы
└── main.py                  # точка входа
```

Каждый доменный модуль содержит `models.py`, `models_dto.py`, `repository.py`,
`service.py`, `depends.py`, `views.py` и `exception.py` (там, где применимо).
Правила проекта и соглашения описаны в [rules_project.md](rules_project.md).

---

## Ключевые инженерные решения

| Решение | Что даёт |
| :--- | :--- |
| **Unit of Work** | Сервисы получают `uow`, а не сырую `AsyncSession`; репозитории не коммитят; транзакция управляется в одном месте. |
| **Transactional Outbox** | Событие и изменение данных сохраняются в одной транзакции. При недоступности Kafka событие не теряется и будет доставлено после восстановления. |
| **Идемпотентный Consumer** | Повторная доставка сообщения не создаёт дублей: обработанные сообщения фиксируются в `processed_messages` в той же транзакции, что и доменные изменения. |
| **Retry + DLQ** | Ошибка обработчика ретраится с backoff; «отравленное» сообщение уходит в `upload.dead_letter` с исходными topic/partition/offset. Смещение коммитится только после успеха или DLQ. |
| **Конкурентно-безопасный лимит обработок** | Строка пользователя блокируется `SELECT ... FOR UPDATE`, затем считается число активных заявок. Параллельные запросы не превышают лимит. |
| **Извлечение текста без блокировки event loop** | Парсинг PDF/DOCX выполняется в `asyncio.to_thread`. |
| **Ownership-проверки** | Любая операция над требованием/резюме/обработкой проверяет `user_id` владельца из JWT. |
| **Обратная совместимость** | Старые пути `/create_requirement/text`, `/start_processing`, `/delete_*` сохранены как deprecated-алиасы с прежними статусами и полями ответа. |
| **Alembic + `alembic check`** | Схема БД версионируется, CI проверяет отсутствие drift между моделями и миграциями. |
| **Тесты без внешних Kafka/Redis** | `fakeredis`, in-memory Kafka producer, подмена Unit of Work; в CI нужен только PostgreSQL. |

---

## Стек

- Python 3.13
- FastAPI, Uvicorn
- SQLAlchemy 2.0 (async), asyncpg, PostgreSQL
- Pydantic v2
- Alembic
- Redis (`redis.asyncio`, SlowAPI)
- Kafka (`aiokafka`)
- PyMuPDF, python-docx
- Pytest, pytest-asyncio, httpx, fakeredis

---

## Запуск

### Docker Compose

```bash
cp .env.example .env
docker compose up -d --build
```

Сервис: `http://localhost:8001`, Swagger: `http://localhost:8001/docs`.

В `docker compose` поднимаются PostgreSQL, Redis, Kafka и приложение.
При старте контейнера приложения сначала выполняется `alembic upgrade head`.

### Локально

Нужны PostgreSQL и Redis. Kafka опциональна: при `KAFKA_ENABLED=false` сервис
стартует, а события накапливаются в transactional outbox.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements-dev.txt

cp .env.example .env
# применить миграции к пустой БД
alembic upgrade head

python src/main.py
```

### Важно про legacy-базу

Начальная миграция рассчитана на **новую пустую схему**. В старой версии сервиса
не было Alembic, а таблицы `users`, `requirements`, `resumes`, `processing` имели
другой набор колонок. Для существующей dev-базы удалите/пересоздайте схему
(`python -m src.tools.drop_schema`), затем выполните `alembic upgrade head`.

### Интеграция с auth service

- `SECRET_KEY` и `ALGORITHM` должны совпадать с auth service.
- Access-токен проверяется локально, без похода в auth service.
- Пользователи приходят событием `user.created` и сохраняются как проекция
  (`user_id`, `username`, `full_name`, `created_at`).
- Если Kafka выключена, пользователь не появится в локальной проекции, и запросы
  с его токеном будут получать `401`.

---

## API

Все эндпоинты, кроме `/health` и `/ready`, требуют
`Authorization: Bearer <access_token>`.

### Требования

| Метод | Путь | Описание | Успех |
| :--- | :--- | :--- | :--- |
| `POST` | `/requirements/text` | Создать требование из JSON `{"requirement": "..."}` | `201` |
| `POST` | `/requirements/file` | Создать требование из файла (`multipart/form-data`, поле `file`) | `201` |
| `GET` | `/requirements?skip=0&limit=20` | Список требований пользователя | `200` |
| `GET` | `/requirements/{requirement_id}` | Требование по ID | `200` |
| `DELETE` | `/requirements` | Удалить требования `{"requirement_ids": [1, 2]}` | `200` |

### Резюме

| Метод | Путь | Описание | Успех |
| :--- | :--- | :--- | :--- |
| `POST` | `/resumes/text` | Создать резюме `{"resume": "...", "requirement_id": 1}` | `201` |
| `POST` | `/resumes/file` | Создать резюме из файла (`requirement_id` + `file`) | `201` |
| `GET` | `/resumes?skip=0&limit=20&requirement_id=1` | Список резюме пользователя (опциональный фильтр) | `200` |
| `GET` | `/resumes/{resume_id}` | Резюме по ID | `200` |
| `DELETE` | `/resumes` | Удалить резюме `{"resume_ids": [1, 2]}` | `200` |

### Обработка

| Метод | Путь | Описание | Успех |
| :--- | :--- | :--- | :--- |
| `POST` | `/processing/start` | Создать заявку `{"resume_id": 1}` | `202` |
| `GET` | `/processing?skip=0&limit=20&resume_id=1` | Список заявок пользователя | `200` |
| `GET` | `/processing/{processing_id}` | Заявка по ID | `200` |
| `DELETE` | `/processing` | Удалить заявки `{"processing_ids": [1, 2]}` | `200` |

`DELETE`-эндпоинты принимают JSON-body.

### Legacy API (deprecated)

Для существующих клиентов сохранены прежние маршруты. Это тонкие обёртки над теми
же сервисами: бизнес-логика не дублируется, а в Swagger маршруты помечены
`deprecated`. Формат ответа и статус `200` сохранены как в старой версии.

| Метод | Старый путь | Новый путь |
| :--- | :--- | :--- |
| `POST` | `/create_requirement/text` | `/requirements/text` |
| `POST` | `/create_requirement/file` | `/requirements/file` |
| `POST` | `/create_resume/text` | `/resumes/text` |
| `POST` | `/create_resume/file` | `/resumes/file` |
| `POST` | `/start_processing` | `/processing/start` |
| `DELETE` | `/delete_processing` | `/processing` |
| `DELETE` | `/delete_resumes` | `/resumes` |
| `DELETE` | `/delete_requirements` | `/requirements` |

Новые интеграции должны использовать RESTful-маршруты.

### Служебные

| Метод | Путь | Описание |
| :--- | :--- | :--- |
| `GET` | `/health` | Liveness: сервис запущен |
| `GET` | `/ready` | Readiness: PostgreSQL, Redis, статус Kafka. Kafka не блокирует readiness, т.к. события буферизуются в outbox |

### Коды ошибок

| Код | Причина |
| :--- | :--- |
| `400` | пустой/повреждённый файл, доменная валидация |
| `401` | отсутствует/невалиден JWT, пользователь не синхронизирован |
| `403` | ресурс принадлежит другому пользователю |
| `404` | требование/резюме/обработка не найдены |
| `409` | конфликт с текущим состоянием БД |
| `413` | превышены лимиты длины текста или размера файла |
| `415` | неподдерживаемый формат файла |
| `422` | ошибка валидации Pydantic |
| `429` | превышен лимит обработок или rate limit |
| `500` | необработанная ошибка сервиса |

---

## События Kafka

### Входящие

| Топик | Payload | Обработка |
| :--- | :--- | :--- |
| `user.created` | `{user_id, username, full_name, created_at}` | Идемпотентное создание/обновление проекции пользователя |

### Исходящие

| Топик | Payload |
| :--- | :--- |
| `requirement.created` | `{requirement_id, user_id, requirement}` |
| `resume.created` | `{resume_id, user_id, requirement_id, resume}` |
| `processing.requested` | `{processing_id, resume_id, requirement_id, user_id, resume, requirement}` |
| `processing.deleted` | `{processing_ids, resume_ids}` |
| `resume.deleted` | `{resume_ids, processing_ids, requirement_ids}` |
| `requirement.deleted` | `{requirement_ids, resume_ids, processing_ids, user_id}` |
| `upload.dead_letter` | `{original_topic, original_partition, original_offset, key, payload, error, attempts, failed_at}` |

Формат payload создающих/удаляющих событий сохранён совместимым с legacy-версией.
В Kafka-заголовке `event-id` передаётся идентификатор outbox-события.
Ключ сообщения — `user_id`, что сохраняет порядок событий одного пользователя
в пределах партиции.

---

## Надёжность доставки событий

1. Сервис меняет данные и добавляет запись в `outbox_messages` **одной транзакцией**.
2. `OutboxWorker` выбирает пачку `pending`-событий с
   `FOR UPDATE SKIP LOCKED` — несколько реплик сервиса могут работать параллельно.
3. При успешной отправке событие получает `published`, при ошибке — увеличивается
   `attempts` и выставляется backoff; после `OUTBOX_MAX_ATTEMPTS` статус `failed`.
4. Consumer обрабатывает сообщения с ручным commit: сначала транзакция БД
   (пользователь + `processed_messages`), затем commit offset в Kafka.
5. При исключении обработчик ретраится; после исчерпания ретраев сообщение
   отправляется в DLQ, после чего offset коммитится.

Гарантия доставки — **at-least-once**, дедупликация на стороне consumer —
через таблицу `processed_messages`. Это осознанный компромисс: exactly-once
между PostgreSQL и Kafka без распределённой транзакции недостижима.

---

## Бизнес-правила и лимиты

- **Владение**: список возвращает только данные текущего пользователя; доступ по ID,
  удаление и запуск обработки проверяют владельца и возвращают `403`.
- **Каскадное удаление**: удаление требования удаляет его резюме и обработки;
  удаление резюме удаляет его обработки. События публикуются явно, без
  ORM/БД cascade.
- **Лимит активных обработок**: `MAX_ACTIVE_PROCESSING` (по умолчанию 3).
  При превышении пользователь получает `429`, а запуск временно блокируется
  в Redis на `PROCESSING_BLOCK_SECONDS`.
- **Файлы**: расширения из `ALLOWED_EXTENSIONS` (`.txt`, `.docx`, `.pdf`),
  размер до `MAX_FILE_SIZE_BYTES`, извлечение текста из DOCX включает параграфы
  и таблицы, PDF обрабатывается постранично.
- **Ограничения текста**: `MAX_REQUIREMENT_CHARS`, `MAX_RESUME_CHARS`.
- **Rate limiting**: SlowAPI, ключ — реальный IP клиента (`X-Real-IP`,
  последний IP из `X-Forwarded-For`, иначе remote address).

Подробнее о Redis-ключах — в [readme_redis.md](readme_redis.md).

---

## Конфигурация

Основные переменные окружения (полный пример — в `.env.example`):

| Переменная | Назначение | По умолчанию |
| :--- | :--- | :--- |
| `SECRET_KEY`, `ALGORITHM` | проверка JWT | —, `HS256` |
| `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME` | PostgreSQL | `localhost`, `5432`, ... |
| `REDIS_HOST`, `REDIS_PORT` | Redis | `localhost`, `6379` |
| `KAFKA_ENABLED`, `KAFKA_BOOTSTRAP_SERVERS` | Kafka | `true`, `localhost:9092` |
| `KAFKA_CONSUMER_GROUP` | consumer group | `upload-service-group` |
| `TOPIC_*` | имена топиков | см. `.env.example` |
| `MAX_REQUIREMENT_CHARS` | лимит требования | `10000` |
| `MAX_RESUME_CHARS` | лимит резюме | `20000` |
| `MAX_FILE_SIZE_BYTES` | лимит файла | `10000000` |
| `MAX_ACTIVE_PROCESSING` | лимит одновременных обработок | `3` |
| `PROCESSING_BLOCK_SECONDS` | TTL Redis-блокировки | `30` |
| `OUTBOX_MAX_ATTEMPTS` | попыток публикации | `10` |
| `OUTBOX_BATCH_SIZE` | размер пачки outbox | `100` |
| `OUTBOX_POLL_INTERVAL_SECONDS` | интервал воркера | `1` |
| `OUTBOX_BACKOFF_SECONDS` | базовый backoff | `2` |
| `KAFKA_CONSUMER_MAX_RETRIES` | ретраи обработчика | `3` |
| `MODE` | `DEV` / `PROD` / `TEST` | `DEV` |
| `PORT` | порт приложения | `8001` |

В `PROD`/`PRODUCTION` Swagger/OpenAPI отключаются.

---

## Тесты

```bash
pytest
```

Тесты проверяют:

- контракты ответов через Response DTO и пагинацию;
- создание требований/резюме из текста и файлов txt/docx/pdf;
- валидацию форматов, пустых/повреждённых/слишком больших файлов;
- ownership и `401` для невалидных/неизвестных токенов;
- каскадное удаление и содержимое событий;
- transactional outbox: публикацию, идемпотентность, ретраи, статус `failed`;
- Kafka-consumer: дедупликацию, ретраи, DLQ;
- конкурентно-безопасный лимит обработок (два параллельных запроса);
- health/readiness.

Тестам нужен только PostgreSQL (в CI поднимается сервис `postgres`).
Redis заменён `fakeredis`, Kafka — in-memory producer и фейковыми сообщениями.

CI (`.github/workflows/main.yml`): компиляция, `alembic upgrade head`,
`alembic check`, `pytest`.

---

## Дополнительные документы

- [rules_project.md](rules_project.md) — правила разработки и структура проекта.
- [readme_redis.md](readme_redis.md) — назначение Redis-ключей.
