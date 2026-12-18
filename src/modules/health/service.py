import logging
from typing import Any, Optional

from redis.asyncio import Redis
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.core.config import Config
from src.modules.health.models_dto import HealthResponseDTO, ReadinessResponseDTO

logger = logging.getLogger(__name__)


class HealthService:
    SERVICE_NAME = "upload_service"
    VERSION = "2.0.0"

    def __init__(
        self,
        config: Config,
        redis: Redis,
        event_producer: Optional[Any] = None,
        session_factory: Optional[async_sessionmaker[AsyncSession]] = None,
    ):
        self.config = config
        self.redis = redis
        self.event_producer = event_producer
        self.session_factory = session_factory or config.db_connection.session_local

    async def live(self) -> HealthResponseDTO:
        return HealthResponseDTO(
            status="ok",
            service=self.SERVICE_NAME,
            version=self.VERSION,
        )

    async def ready(self) -> ReadinessResponseDTO:
        database = await self._check_database()
        redis_status = await self._check_redis()

        if not self.config.kafka.enabled:
            kafka_status = "disabled"
        elif self.event_producer is not None and self.event_producer.is_running:
            kafka_status = "connected"
        else:
            kafka_status = "unavailable"

        # Kafka не входит в readiness: события буферизуются в transactional outbox.
        status = (
            "ready"
            if database == "connected" and redis_status == "connected"
            else "not_ready"
        )

        return ReadinessResponseDTO(
            status=status,
            database=database,
            redis=redis_status,
            kafka=kafka_status,
        )

    async def _check_database(self) -> str:
        try:
            async with self.session_factory() as session:
                await session.execute(text("SELECT 1"))
            return "connected"
        except Exception as exc:
            logger.warning(f"Readiness database check failed: {exc}")
            return "unavailable"

    async def _check_redis(self) -> str:
        try:
            await self.redis.ping()
            return "connected"
        except Exception as exc:
            logger.warning(f"Readiness Redis check failed: {exc}")
            return "unavailable"
