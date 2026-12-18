# Redis в Upload Service

Redis используется для двух задач:

1. **Rate limiting** (SlowAPI) на публичных/мутирующих эндпоинтах.
2. **Краткосрочная блокировка** повторного запуска обработки после превышения
   лимита активных заявок.

Количество активных обработок **не хранится в Redis**. Источник истины —
таблица `processing` в PostgreSQL; проверка лимита выполняется под блокировкой
строки пользователя (`SELECT ... FOR UPDATE`) и поэтому конкурентно-безопасна.
Redis-счётчики из legacy-версии удалены: они могли рассинхронизироваться с БД.

---

## Ключи приложения

### Блокировка запуска обработки

**Ключ:** `upload:processing:block:{user_id}`  
**Значение:** `"1"`  
**TTL:** `PROCESSING_BLOCK_SECONDS` (по умолчанию 30 секунд)

Устанавливается, когда пользователь превысил `MAX_ACTIVE_PROCESSING`.
Пока ключ существует, `POST /processing/start` возвращает
`429 Too Many Requests` (`ProcessingBlocked`). Ключ автоматически истекает;
после удаления обработок пользователь снова может запускать новые.

---

## Rate limiting

SlowAPI использует Redis как storage (`config.env.redis_url`) в режиме,
отличном от `TEST`. Ключи и TTL формируются библиотекой `limits` по правилам
декораторов (`@limiter.limit("60/minute")` и т.д.).

В тестах (`MODE=TEST`) limiter отключён и использует `memory://`, поэтому
Redis для тестов не требуется.

---

## Что было в legacy-версии и почему удалено

| Legacy-ключ | Замена |
| :--- | :--- |
| `upload:processed_message:{message_id}` | Таблица `processed_messages` — durable-идемпотентность Kafka-consumer, переживает рестарт и очистку Redis |
| `upload:start_processing_bloc:{user_id}` | `upload:processing:block:{user_id}` |
| `upload:running_processing:{user_id}` | `SELECT count(*) FROM processing WHERE user_id = ...` под `FOR UPDATE` на строке пользователя |

---

## Ручная диагностика

```bash
redis-cli keys "upload:*"
redis-cli ttl "upload:processing:block:<user_id>"
redis-cli del "upload:processing:block:<user_id>"   # аварийное снятие блокировки
```

Удаление ключа блокировки безопасно: оно не меняет данные БД и лишь разрешает
новый запуск, который всё равно будет проверен по лимиту и ownership.
