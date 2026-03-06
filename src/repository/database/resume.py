from typing import List

from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.database.models import Resumes
from src.service.config.schemas import Config


class ResumeRepository:

    def __init__(self, session_db: AsyncSession, config: Config):
        self.session_db = session_db
        self.conf = config

    async def add(
        self,
        user_id: int,
        requirement_id: int,
        resume: str
    ) -> Resumes:
        new_resume = Resumes(
            requirement_id=requirement_id,
            user_id=user_id,
            resume=resume,
        )

        self.session_db.add(new_resume)

        return new_resume

    async def get(self, resume_ids: List[int]) -> List[Resumes] | None:
        """Вернёт с подгруженными `processing`"""
        result_db = await self.session_db.execute(
            select(Resumes)
            .where(Resumes.resume_id.in_(resume_ids))
            .options(selectinload(Resumes.processing))
        )
        return result_db.scalars().all()

    async def get_resume_ids_by_requirements(self, requirement_ids: List[int]) -> List[int]:
        result = await self.session_db.execute(
            select(Resumes.resume_id)
            .where(Resumes.requirement_id.in_(requirement_ids))
        )
        return result.scalars().all()

    async def delete_resume(self, resume_ids: List[int]):
        await self.session_db.execute(
            delete(Resumes)
            .where(Resumes.resume_id.in_(resume_ids))
        )