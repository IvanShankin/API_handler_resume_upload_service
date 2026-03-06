
## Хранение Redis:

### Данные об завершённых обработках с kafka 
**Ключ:** `upload:processed_message:{message_id}`  
**Значение:** `"_"`

**TTL:**  
- 5 часов


### Блок по новым запросам на обработку 
**Ключ:** `upload:start_processing_bloc:{user_id}`  
**Значение:** `"_"`

**TTL:**  
- 30 секунд


### Количество запросов на обработку в минуту
**Ключ:** `upload:running_processing:{user_id}`  
**Значение:** `"int"`

**TTL:**  
- 60 секунд