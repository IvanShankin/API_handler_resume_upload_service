from typing import List, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.base.repository_model import BaseRepository
from src.modules.processing.models import Processing
from src.modules.requirements.models import Requirement
from src.modules.resumes.models import Resume


class RequirementsRepository(BaseRepository[Requirement]):
    def __init__(self, session: AsyncSession):
        super().__init__(session=session, model=Requirement)

    async def get_by_user_id(
        self,
        user_id: int,
        skip: int = 0,
        limit: int = 20,
    ) -> List[Requirement]:
        stmt = (
            select(Requirement)
            .where(Requirement.user_id == user_id)
            .order_by(Requirement.created_at.desc(), Requirement.requirement_id.desc())
            .offset(skip)
            .limit(limit)
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def count_by_user_id(self, user_id: int) -> int:
        stmt = select(func.count()).select_from(Requirement).where(
            Requirement.user_id == user_id
        )
        result = await self.session.execute(stmt)
        return int(result.scalar_one())

    async def get_resume_ids(self, requirement_ids: List[int]) -> List[int]:
        if not requirement_ids:
            return []
        stmt = (
            select(Resume.resume_id)
            .where(Resume.requirement_id.in_(requirement_ids))
            .order_by(Resume.resume_id.asc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def get_processing_ids(self, requirement_ids: List[int]) -> List[int]:
        if not requirement_ids:
            return []
        stmt = (
            select(Processing.processing_id)
            .where(Processing.requirement_id.in_(requirement_ids))
            .order_by(Processing.processing_id.asc())
        )
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def find_by_id(self, requirement_id: int) -> Optional[Requirement]:
        return await self.get_by_id(requirement_id)
