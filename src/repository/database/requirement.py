from typing import List

from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.database.models import Resumes, Requirements
from src.service.config.schemas import Config


class RequirementRepository:

    def __init__(self, session_db: AsyncSession, config: Config):
        self.session_db = session_db
        self.conf = config

    async def add(
        self,
        user_id: int,
        requirements: str,
    ) -> Requirements:
        new_requirement = Requirements(
            user_id=user_id,
            requirements=requirements,
        )

        self.session_db.add(new_requirement)

        return new_requirement

    async def get(self, requirement_ids: List[int]) -> List[Requirements]:
        result_db = await self.session_db.execute(
            select(Requirements)
            .where(Requirements.requirement_id.in_(requirement_ids))
            .options(selectinload(Requirements.resume))
        )
        return result_db.scalars().all()

    async def delete(self, requirement_ids: List[int]):
        await self.session_db.execute(
            delete(Requirements)
            .where(Requirements.requirement_id.in_(requirement_ids))
        )