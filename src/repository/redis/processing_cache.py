from typing import List

from redis.asyncio import Redis

from src.database.models import Processing
from src.repository.redis.base import BaseCache
from src.service.config.schemas import Config


class ProcessingCacheRepository:

    def __init__(self, redis_session: Redis, config: Config):
        self.redis_session = redis_session
        self.conf = config

    async def get_block(self, user_id: int) -> bool:
        """Вернёт наличие блока у пользователя на создание обработок"""
        result = await self.redis_session.get(
            name=f"upload:start_processing_bloc:{user_id}",
        )
        return bool(result)

    async def get_running_processing(self, user_id: int) -> int:
        result = await self.redis_session.get(
            name=f"upload:running_processing:{user_id}",
        )
        return int(result) if result else 0

    async def set_block(self, user_id: int) -> None:
        await self.redis_session.setex(
            name=f"upload:start_processing_bloc:{user_id}",
            time=self.conf.lifespan_redis.block_processing,
            value="_"
        )

    async def inc_running_processing(self, user_id: int) -> None:
        new_value = await self.get_running_processing(user_id) + 1
        await self.redis_session.setex(
            name=f"upload:running_processing:{user_id}",
            time=self.conf.lifespan_redis.running_processing,
            value=new_value
        )
