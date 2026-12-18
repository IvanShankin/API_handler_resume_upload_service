import asyncio
import logging
import socket
import time
from datetime import datetime
from typing import Optional, Union

import orjson
from aiokafka import AIOKafkaProducer
from pydantic import BaseModel

from src.core.config import Config
from src.modules.events.exception import EventPublishError
from src.modules.events.models_dto import UserCreatedEvent

logger = logging.getLogger(__name__)


class EventProducer:
    """Асинхронный Kafka Producer для публикации доменных событий."""

    def __init__(self, config: Config):
        self.config = config
        self._bootstrap_servers = config.kafka.bootstrap_servers
        self._producer: Optional[AIOKafkaProducer] = None
        self._started = False
        self._start_lock = asyncio.Lock()
        self._last_start_failure_at: Optional[float] = None
        self._start_failure_cooldown_seconds = 5.0

    @property
    def is_running(self) -> bool:
        return self._started and self._producer is not None

    async def start(self) -> None:
        async with self._start_lock:
            if self._started:
                return

            if (
                self._last_start_failure_at is not None
                and time.monotonic() - self._last_start_failure_at
                < self._start_failure_cooldown_seconds
            ):
                raise EventPublishError(
                    "Kafka producer is unavailable (recent connection failure)"
                )

            producer = AIOKafkaProducer(
                bootstrap_servers=self._bootstrap_servers,
                client_id=f"upload-service-{socket.gethostname()}",
                acks="all",
                enable_idempotence=True,
                retry_backoff_ms=500,
                request_timeout_ms=30000,
                max_batch_size=16384,
                linger_ms=10,
            )
            try:
                await producer.start()
            except Exception as exc:
                try:
                    await producer.stop()
                except Exception:
                    pass
                self._producer = None
                self._started = False
                self._last_start_failure_at = time.monotonic()
                raise EventPublishError(f"Kafka producer is unavailable: {exc}") from exc

            self._producer = producer
            self._started = True
            self._last_start_failure_at = None
            logger.info("Kafka EventProducer successfully started.")

    async def stop(self) -> None:
        async with self._start_lock:
            if self._started and self._producer is not None:
                try:
                    await self._producer.stop()
                    logger.info("Kafka EventProducer stopped.")
                except Exception as exc:
                    logger.warning(f"Error stopping Kafka EventProducer: {exc}")
                finally:
                    self._producer = None
                    self._started = False

    async def send_message(
        self,
        topic: str,
        value: Union[dict, str, bytes, BaseModel],
        key: Optional[str] = None,
        headers: Optional[dict[str, str]] = None,
    ) -> None:
        """Отправляет сообщение и пробрасывает ошибку, чтобы outbox мог повторить попытку."""
        if not self._started:
            await self.start()

        if self._producer is None:
            raise EventPublishError("Kafka producer is not initialized")

        if isinstance(value, BaseModel):
            value = value.model_dump(mode="json")

        if isinstance(value, dict):
            payload_bytes = orjson.dumps(value)
        elif isinstance(value, str):
            payload_bytes = value.encode("utf-8")
        else:
            payload_bytes = value

        key_bytes = key.encode("utf-8") if isinstance(key, str) else None
        header_items = (
            [(name, header_value.encode("utf-8")) for name, header_value in headers.items()]
            if headers
            else None
        )

        try:
            await self._producer.send_and_wait(
                topic=topic,
                key=key_bytes,
                value=payload_bytes,
                headers=header_items,
            )
            logger.info(f"Published message to Kafka topic '{topic}'.")
        except Exception as exc:
            logger.exception(f"Error sending message to Kafka topic '{topic}': {exc}")
            raise EventPublishError(
                f"Error sending message to Kafka topic '{topic}': {exc}"
            ) from exc

    async def publish_user_created(
        self,
        user_id: int,
        username: str,
        full_name: str,
        created_at: datetime,
    ) -> None:
        event = UserCreatedEvent(
            user_id=user_id,
            username=str(username),
            full_name=full_name,
            created_at=created_at,
        )
        await self.send_message(
            topic=self.config.kafka.user_created,
            key="new_user",
            value=event,
        )
