from logging import Logger

from orjson import orjson

from src.exeptions.service_exc import IDAlreadyExists
from src.repository.redis.kafka_message_cache import KafkaMessageCacheRepository
from src.schemas.kafka_data import NewUser
from src.service.config.schemas import Config
from src.service.users import UserService


class KafkaEventHandlerService:

    def __init__(
        self,
        user_service: UserService,
        kafka_message_cache: KafkaMessageCacheRepository,
        logger: Logger,
        config: Config
    ):
        self.user_service = user_service
        self.kafka_message_cache = kafka_message_cache
        self.logger = logger
        self.conf = config

        # Обработчики для каждого топика
        self.handlers = {
            self.conf.kafka_topics.user_created: self._new_user,
        }

    def _get_message_uid(self, msg) -> str:
        return f"{msg.topic}:{msg.partition}:{msg.offset}"

    async def _new_user(self, data: dict):
        new_user_data = NewUser(**data)
        try:
            await self.user_service.create_user(user_id=new_user_data.user_id)
        except IDAlreadyExists:
            self.logger.warning(
                f"Пользователь с данным ID = {new_user_data.user_id} уже имеется и не будет добавлен"
            )

    async def handler_messages(self, msg):
        """
        :return: Успех обработки. Если уже было обработанно ранее, то вернёт False
        """
        self.logger.info(f"Получено новое сообщение от kafka")
        message_id = self._get_message_uid(msg)

        if await self.kafka_message_cache.get(message_id):
            return

        data = orjson.loads(msg.value.decode("utf-8"))
        key = (
            msg.key.decode("utf-8")
            if msg.key
            else None
        )

        try:
            handler = self.handlers.get(msg.topic)
            if handler:
                await handler(data)
            else:
                self.logger.warning(f"Не нашли топик из config для сообщения. Топик: {msg.topic}")

            # записываем что сообщение обработано
            await self.kafka_message_cache.set(message_id)
        except Exception:
            self.logger.exception(
                f"Обработка сообщения из kafka завершилась с ошибкой. Данные о сообщении: \n"
                f"data: {data}\n"
                f"key: {key}\n"
                f"message_id: {message_id}\n\n"
                "Ошибка: "
            )
