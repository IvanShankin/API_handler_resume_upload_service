import logging
from datetime import UTC, datetime, timedelta

import orjson
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.core.config import Config
from src.modules.base.unit_of_work import SqlAlchemyUnitOfWork
from src.modules.events.models import OutboxStatus
from src.modules.events.models_dto import UserCreatedEvent
from src.modules.events.producer import EventProducer
from src.modules.users.service import UsersService

logger = logging.getLogger(__name__)


class OutboxDispatcherService:
    """
    Публикует накопленные в outbox события в Kafka.
    События выбираются с блокировкой SKIP LOCKED, поэтому несколько экземпляров
    сервиса могут работать параллельно. Гарантия доставки — at-least-once,
    идемпотентность обеспечивается на стороне consumer'ов.
    """

    def __init__(
        self,
        config: Config,
        producer: EventProducer,
        session_factory: async_sessionmaker[AsyncSession],
    ):
        self.config = config
        self.producer = producer
        self.session_factory = session_factory

    async def dispatch_once(self) -> int:
        now = datetime.now(UTC)
        processed = 0

        async with SqlAlchemyUnitOfWork(self.session_factory) as uow:
            messages = await uow.outbox.get_pending_batch(
                limit=self.config.outbox.batch_size,
                now=now,
            )

            for message in messages:
                processed += 1
                message.attempts += 1
                try:
                    await self.producer.send_message(
                        topic=message.topic,
                        value=message.payload,
                        key=message.key,
                        headers={"event-id": message.event_id},
                    )
                except Exception as exc:
                    message.last_error = str(exc)[:4000]
                    if message.attempts >= self.config.outbox.max_attempts:
                        message.status = OutboxStatus.FAILED
                    else:
                        delay = self.config.outbox.backoff_seconds * (
                            2 ** (message.attempts - 1)
                        )
                        message.available_at = now + timedelta(seconds=delay)
                else:
                    message.status = OutboxStatus.PUBLISHED
                    message.published_at = now
                    message.last_error = None

            await uow.commit()

        return processed


class DomainEventConsumerService:
    """Маршрутизирует входящие Kafka-события в доменные сервисы."""

    def __init__(
        self,
        config: Config,
        session_factory: async_sessionmaker[AsyncSession],
    ):
        self.config = config
        self.session_factory = session_factory

    async def handle(self, message) -> None:
        message_id = f"{message.topic}:{message.partition}:{message.offset}"

        if message.topic != self.config.kafka.user_created:
            logger.warning(f"Unsupported Kafka topic received: {message.topic}")
            return

        data = orjson.loads(message.value)
        event = UserCreatedEvent.model_validate(data)

        async with SqlAlchemyUnitOfWork(self.session_factory) as uow:
            users_service = UsersService(uow=uow)
            await users_service.handle_user_created(
                event=event,
                message_id=message_id,
                topic=message.topic,
            )
