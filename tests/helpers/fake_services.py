from typing import Any, List, Optional

from pydantic import BaseModel

from src.core.config import Config, create_config
from src.modules.events.producer import EventProducer


class ProducerMessage(BaseModel):
    topic: str
    value: Any
    key: Optional[str] = None
    headers: dict[str, str] = {}


class KafkaTestProducer(EventProducer):
    """In-memory Kafka producer для тестов."""

    def __init__(self, config: Optional[Config] = None):
        super().__init__(config=config or create_config())
        self.all_message: List[ProducerMessage] = []
        self._started = True

    @property
    def is_running(self) -> bool:
        return True

    async def start(self) -> None:
        self._started = True

    async def stop(self) -> None:
        self._started = False

    async def send_message(
        self,
        topic: str,
        value: Any,
        key: Optional[str] = None,
        headers: Optional[dict[str, str]] = None,
    ) -> None:
        if isinstance(value, BaseModel):
            value = value.model_dump(mode="json")
        self.all_message.append(
            ProducerMessage(
                topic=topic,
                value=value,
                key=key,
                headers=headers or {},
            )
        )

    def clear(self) -> None:
        self.all_message.clear()


class FakeAdminClient:
    """Mock Kafka Admin для тестов."""

    def __init__(self, config: Optional[Config] = None):
        self.config = config or create_config()

    async def list_topics(self) -> List[str]:
        return self.config.kafka.all_topics

    async def create_topics(self, topics) -> None:
        pass

    async def close(self) -> None:
        pass


class FakeKafkaMessage:
    def __init__(
        self,
        data: Any,
        topic: str = "user.created",
        key: Optional[str] = None,
        partition: int = 0,
        offset: int = 0,
    ) -> None:
        self.topic = topic
        self.partition = partition
        self.offset = offset
        self.key = key.encode("utf-8") if key is not None else None
        if isinstance(data, (bytes, bytearray)):
            self.value = bytes(data)
        else:
            import orjson

            self.value = orjson.dumps(data)
