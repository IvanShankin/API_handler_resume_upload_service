from typing import Optional

import pytest_asyncio

from src.modules.requirements.models import Requirement
from tests.modules.requirements.fixtures.factory import create_requirement_factory
from tests.modules.requirements.fixtures.models_dto import (
    CreateRequirementFixtureDTO,
)


@pytest_asyncio.fixture(scope="function")
async def create_requirement_fixture(session_db):
    async def _factory(
        new_requirement: Optional[CreateRequirementFixtureDTO] = None,
        user_id: Optional[int] = None,
    ) -> Requirement:
        return await create_requirement_factory(
            session_db=session_db,
            new_requirement=new_requirement,
            user_id=user_id,
        )

    return _factory
