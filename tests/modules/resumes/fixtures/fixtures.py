from typing import Optional

import pytest_asyncio

from src.modules.resumes.models import Resume
from tests.modules.resumes.fixtures.factory import create_resume_factory
from tests.modules.resumes.fixtures.models_dto import CreateResumeFixtureDTO


@pytest_asyncio.fixture(scope="function")
async def create_resume_fixture(session_db):
    async def _factory(
        new_resume: Optional[CreateResumeFixtureDTO] = None,
        user_id: Optional[int] = None,
        requirement_id: Optional[int] = None,
    ) -> Resume:
        return await create_resume_factory(
            session_db=session_db,
            new_resume=new_resume,
            user_id=user_id,
            requirement_id=requirement_id,
        )

    return _factory
