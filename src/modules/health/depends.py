from fastapi import Depends, Request
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.core.config import Config
from src.modules.depends import get_config, get_redis, get_session_factory
from src.modules.health.service import HealthService


def get_health_service(
    request: Request,
    config: Config = Depends(get_config),
    redis: Redis = Depends(get_redis),
    session_factory: async_sessionmaker[AsyncSession] = Depends(get_session_factory),
) -> HealthService:
    return HealthService(
        config=config,
        redis=redis,
        event_producer=getattr(request.app.state, "event_producer", None),
        session_factory=session_factory,
    )
