from typing import Optional

import pytest_asyncio

from src.modules.users.models import User
from tests.modules.users.fixtures.factory import create_user_factory
from tests.modules.users.fixtures.models_dto import CreateUserFixtureDTO


@pytest_asyncio.fixture(scope="function")
async def create_user_fixture(session_db):
    async def _factory(
        new_user: Optional[CreateUserFixtureDTO] = None,
    ) -> User:
        return await create_user_factory(session_db=session_db, new_user=new_user)

    return _factory
