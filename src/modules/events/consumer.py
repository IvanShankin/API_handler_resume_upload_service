import asyncio
import base64
import logging
import socket
from datetime import UTC, datetime
from typing import Any, Awaitable, Callable, List, Optional

import orjson
from aiokafka import AIOKafkaConsumer

from src.core.config import Config
from src.modules.events.exception import EventConsumeError
from src.modules.events.models_dto import DeadLetterEventDTO
from src.modules.events.producer import EventProducer

logger = logging.getLogger(__name__)

MessageHandler = Callable[[Any], Awaitable[None]]
CommitCallback = Callable[[], Awaitable[None]]


def _decode_kafka_value(value: Optional[bytes]) -> Any:
    if value is None:
        return None
    try:
        return orjson.loads(value)
    except Exception:
        try:
            return value.decode("utf-8")
        except UnicodeDecodeError:
            return base64.b64encode(value).decode("ascii")


class KafkaEventConsumer:
    """
    Низкоуровневый Kafka-consumer:
    - ручной commit после успешной обработки;
    - ретраи обработчика с backoff;
    - отправка «отравленных» сообщений в DLQ;
    - автоматическое переподключение при недоступности брокера.
    """

    def __init__(
        self,
        config: Config,
        handler: MessageHandler,
        producer: EventProducer,
        topics: Optional[List[str]] = None,
    ):
        self.config = config
        self.handler = handler
        self.producer = producer
        self.topics = topics or [config.kafka.user_created]
        self._stop_event = asyncio.Event()
        self._task: Optional[asyncio.Task] = None
        self._consumer: Optional[AIOKafkaConsumer] = None

    @property
    def is_running(self) -> bool:
        return self._task is not None and not self._task.done()

    async def start(self) -> None:
        if self.is_running:
            return
        self._stop_event.clear()
        self._task = asyncio.create_task(self._run(), name="kafka-event-consumer")

    async def stop(self) -> None:
        self._stop_event.set()
        if self._task is None:
            return
        try:
            await asyncio.wait_for(self._task, timeout=10)
        except asyncio.TimeoutError:
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)
        finally:
            self._task = None

    async def _sleep(self, seconds: float) -> None:
        try:
            await asyncio.wait_for(self._stop_event.wait(), timeout=seconds)
        except asyncio.TimeoutError:
            pass

    async def _run(self) -> None:
        while not self._stop_event.is_set():
            consumer = AIOKafkaConsumer(
                *self.topics,
                bootstrap_servers=self.config.kafka.bootstrap_servers,
                group_id=self.config.consumer.group_id,
                client_id=f"upload-service-consumer-{socket.gethostname()}",
                auto_offset_reset="earliest",
                enable_auto_commit=False,
                retry_backoff_ms=2000,
            )
            try:
                await consumer.start()
                self._consumer = consumer
                logger.info(
                    f"Kafka consumer started for topics {self.topics} "
                    f"with group '{self.config.consumer.group_id}'."
                )
                await self._consume_loop(consumer)
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.exception(f"Kafka consumer loop failed: {exc}")
            finally:
                self._consumer = None
                try:
                    await consumer.stop()
                except Exception:
                    pass

            if not self._stop_event.is_set():
                logger.info("Reconnecting Kafka consumer in 2 seconds...")
                await self._sleep(2.0)

    async def _consume_loop(self, consumer: AIOKafkaConsumer) -> None:
        while not self._stop_event.is_set():
            try:
                message = await asyncio.wait_for(consumer.getone(), timeout=1.0)
            except asyncio.TimeoutError:
                continue
            except asyncio.CancelledError:
                raise

            await self.process_record(message, commit=consumer.commit)

    async def process_record(
        self,
        message: Any,
        commit: Optional[CommitCallback] = None,
    ) -> None:
        """
        Обрабатывает одно сообщение. Метод выделен, чтобы его можно было
        тестировать без реального Kafka-брокера.
        """
        max_retries = max(1, self.config.consumer.max_retries)

        for attempt in range(1, max_retries + 1):
            try:
                await self.handler(message)
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                logger.exception(
                    f"Failed to process Kafka message "
                    f"{message.topic}:{message.partition}:{message.offset} "
                    f"(attempt {attempt}/{max_retries}): {exc}"
                )

                if attempt < max_retries:
                    await self._sleep(
                        self.config.consumer.retry_backoff_seconds * attempt
                    )
                    continue

                sent_to_dlq = await self._send_to_dlq(message, exc, attempt)
                if not sent_to_dlq:
                    raise EventConsumeError(
                        "Could not publish message to DLQ; offset will not be committed"
                    ) from exc

                if commit is not None:
                    await commit()
                return

            if commit is not None:
                await commit()
            return

    async def _send_to_dlq(
        self,
        message: Any,
        exception: Exception,
        attempts: int,
    ) -> bool:
        key = (
            message.key.decode("utf-8", errors="replace")
            if isinstance(message.key, (bytes, bytearray))
            else (str(message.key) if message.key is not None else None)
        )
        dead_letter = DeadLetterEventDTO(
            original_topic=message.topic,
            original_partition=message.partition,
            original_offset=message.offset,
            key=key,
            payload=_decode_kafka_value(message.value),
            error=str(exception),
            attempts=attempts,
            failed_at=datetime.now(UTC),
        )
        try:
            await self.producer.send_message(
                topic=self.config.kafka.dead_letter,
                value=dead_letter,
                key=key,
                headers={
                    "source-topic": message.topic,
                    "x-original-offset": str(message.offset),
                },
            )
            return True
        except Exception as exc:
            logger.exception(f"Failed to publish message to DLQ: {exc}")
            return False
