from fastapi import Depends
from redis.asyncio import Redis

from src.core.config import Config
from src.modules.base.unit_of_work import IUnitOfWork
from src.modules.depends import get_config, get_redis, get_uow
from src.modules.processing.cache_service import ProcessingCacheService
from src.modules.processing.service import ProcessingService


def get_processing_cache_service(
    redis: Redis = Depends(get_redis),
    config: Config = Depends(get_config),
) -> ProcessingCacheService:
    return ProcessingCacheService(redis=redis, config=config)


def get_processing_service(
    uow: IUnitOfWork = Depends(get_uow),
    config: Config = Depends(get_config),
    cache_service: ProcessingCacheService = Depends(get_processing_cache_service),
) -> ProcessingService:
    return ProcessingService(
        uow=uow,
        config=config,
        cache_service=cache_service,
    )
