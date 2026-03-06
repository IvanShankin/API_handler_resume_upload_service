from logging import Logger
from fastapi import Depends

from src.infrastructure.kafka import get_producer, ProducerKafka
from src.repository.redis import KafkaMessageCacheRepository, get_kafka_message_cache_repository
from src.service.config import get_config
from src.service.config.schemas import Config
from src.service.kafka.kafka_event_handler import KafkaEventHandlerService
from src.service.kafka.producer_sevice import KafkaProducerService
from src.service.users import UserService, get_users_service
from src.service.utils.logger import get_logger


async def get_kafka_event_handler_service(
    user_service: UserService = Depends(get_users_service),
    kafka_message_cache: KafkaMessageCacheRepository = Depends(get_kafka_message_cache_repository),
    logger: Logger = Depends(get_logger),
    conf: Config = Depends(get_config),
) -> KafkaEventHandlerService:
    return KafkaEventHandlerService(
        user_service=user_service,
        kafka_message_cache=kafka_message_cache,
        logger=logger,
        config=conf,
    )


async def get_kafka_producer_service(
    producer: ProducerKafka = Depends(get_producer),
    logger: Logger = Depends(get_logger),
    conf: Config = Depends(get_config),
) -> KafkaProducerService:
    return KafkaProducerService(
        producer=producer,
        logger=logger,
        config=conf,
    )
