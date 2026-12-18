from typing import Optional

import pytest_asyncio

from src.modules.processing.models import Processing
from tests.modules.processing.fixtures.factory import create_processing_factory
from tests.modules.processing.fixtures.models_dto import (
    CreateProcessingFixtureDTO,
)


@pytest_asyncio.fixture(scope="function")
async def create_processing_fixture(session_db):
    async def _factory(
        new_processing: Optional[CreateProcessingFixtureDTO] = None,
        user_id: Optional[int] = None,
        requirement_id: Optional[int] = None,
        resume_id: Optional[int] = None,
    ) -> Processing:
        return await create_processing_factory(
            session_db=session_db,
            new_processing=new_processing,
            user_id=user_id,
            requirement_id=requirement_id,
            resume_id=resume_id,
        )

    return _factory
