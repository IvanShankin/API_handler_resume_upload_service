from typing import List

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload, joinedload

from src.database.models import Processing
from src.service.config.schemas import Config


class ProcessingRepository:

    def __init__(self, session_db: AsyncSession, config: Config):
        self.session_db = session_db
        self.conf = config

    async def add(
        self,
        resume_id: int,
        requirement_id: int,
        user_id: int,
    ) -> Processing:
        new_processing = Processing(
            resume_id=resume_id,
            requirement_id=requirement_id,
            user_id=user_id,
        )

        self.session_db.add(new_processing)

        return new_processing

    async def get(self, processing_ids: List[int]) -> List[Processing]:
        """Вернёт с подгруженными `resume` и `requirement`"""
        result_db = await self.session_db.execute(
            select(Processing)
            .where(Processing.processing_id.in_(processing_ids))
            .options(
                joinedload(Processing.resume),
                joinedload(Processing.requirement)
            )
        )
        return result_db.scalars().all()

    async def delete(self, processing_ids: List[int]):
        await self.session_db.execute(
            delete(Processing)
            .where(Processing.processing_id.in_(processing_ids))
        )
