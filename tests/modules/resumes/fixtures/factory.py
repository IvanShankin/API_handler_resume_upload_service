from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.resumes.models import Resume
from tests.helpers.functions import random_string
from tests.modules.resumes.fixtures.models_dto import CreateResumeFixtureDTO


async def create_resume_factory(
    session_db: AsyncSession,
    new_resume: Optional[CreateResumeFixtureDTO] = None,
    user_id: Optional[int] = None,
    requirement_id: Optional[int] = None,
) -> Resume:
    if new_resume is None:
        if user_id is None or requirement_id is None:
            raise ValueError("user_id and requirement_id are required for resume factory")
        new_resume = CreateResumeFixtureDTO(
            user_id=user_id,
            requirement_id=requirement_id,
        )

    resume = Resume(
        user_id=new_resume.user_id,
        requirement_id=new_resume.requirement_id,
        resume=new_resume.resume or f"Resume {random_string()}",
    )
    session_db.add(resume)
    await session_db.commit()
    await session_db.refresh(resume)
    return resume
