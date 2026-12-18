from redis.asyncio import Redis

from src.core.config import Config


class ProcessingCacheService:
    """Краткосрочная блокировка запуска обработок в Redis."""

    def __init__(self, redis: Redis, config: Config):
        self.redis = redis
        self.config = config

    @staticmethod
    def _block_key(user_id: int) -> str:
        return f"upload:processing:block:{user_id}"

    async def is_blocked(self, user_id: int) -> bool:
        return bool(await self.redis.exists(self._block_key(user_id)))

    async def set_block(self, user_id: int) -> None:
        await self.redis.setex(
            self._block_key(user_id),
            max(1, self.config.uploads.processing_block_seconds),
            "1",
        )

    async def clear_block(self, user_id: int) -> None:
        await self.redis.delete(self._block_key(user_id))
