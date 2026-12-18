from typing import List, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.base.repository_model import BaseRepository
from src.modules.processing.models import Processing
from src.modules.resumes.models import Resume


class ResumesRepository(BaseRepository[Resume]):
    def __init__(self, session: AsyncSession):
        super().__init__(session=session, model=Resume)

    async def get_by_user_id(
        self,
        user_id: int,
        skip: int = 0,
        limit: int = 20,
        requirement_id: Optional[int] = None,
    ) -> List[Resume]:
        stmt = select(Resume).where(Resume.user_id == user_id)
        if requirement_id is not None:
            stmt = stmt.where(Resume.requirement_id == requirement_id)
        stmt = (
            stmt.order_by(Resume.created_at.desc(), Resume.resume_id.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def count_by_user_id(
        self,
        user_id: int,
        requirement_id: Optional[int] = None,
    ) -> int:
        stmt = select(func.count()).select_from(Resume).where(
            Resume.user_id == user_id
        )
        if requirement_id is not None:
            stmt = stmt.where(Resume.requirement_id == requirement_id)
        result = await self.session.execute(stmt)
        return int(result.scalar_one())

    async def get_processing_ids(self, resume_ids: List[int]) -> List[int]:
        if not resume_ids:
            return []
        stmt = (
            select(Processing.processing_id)
            .where(Processing.resume_id.in_(resume_ids))
            .order_by(Processing.processing_id.asc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
