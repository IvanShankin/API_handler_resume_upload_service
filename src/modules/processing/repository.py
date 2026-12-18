from typing import List, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.base.repository_model import BaseRepository
from src.modules.processing.models import Processing


class ProcessingRepository(BaseRepository[Processing]):
    def __init__(self, session: AsyncSession):
        super().__init__(session=session, model=Processing)

    async def get_by_user_id(
        self,
        user_id: int,
        skip: int = 0,
        limit: int = 20,
        resume_id: Optional[int] = None,
    ) -> List[Processing]:
        stmt = select(Processing).where(Processing.user_id == user_id)
        if resume_id is not None:
            stmt = stmt.where(Processing.resume_id == resume_id)
        stmt = (
            stmt.order_by(
                Processing.created_at.desc(),
                Processing.processing_id.desc(),
            )
            .offset(skip)
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def count_by_user_id(
        self,
        user_id: int,
        resume_id: Optional[int] = None,
    ) -> int:
        stmt = select(func.count()).select_from(Processing).where(
            Processing.user_id == user_id
        )
        if resume_id is not None:
            stmt = stmt.where(Processing.resume_id == resume_id)
        result = await self.session.execute(stmt)
        return int(result.scalar_one())
