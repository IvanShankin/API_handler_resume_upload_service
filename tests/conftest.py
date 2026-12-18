import asyncio
import os

from dotenv import load_dotenv
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

os.environ["MODE"] = "TEST"
load_dotenv(dotenv_path=".test.env", override=False)

import pytest  # noqa: E402
import pytest_asyncio  # noqa: E402

from src.core.config import Config  # noqa: E402
from src.core.database.creating import create_database  # noqa: E402
from src.modules.db_models import (  # noqa: E402
    OutboxMessage,
    ProcessedMessage,
    Processing,
    Requirement,
    Resume,
    User,
)
from tests.fixturs import *  # noqa: F401, F403, E402


@pytest.fixture(scope="session", autouse=True)
def start_test(config_fix: Config):
    if config_fix.env.mode != "TEST":
        raise RuntimeError("Тесты должны запускаться строго с MODE=TEST!")
    asyncio.run(create_database(config_fix))


@pytest_asyncio.fixture(scope="function", autouse=True)
async def clearing_db(session_db: AsyncSession):
    """Очищает БД перед каждым тестом в правильном порядке FK."""
    await session_db.execute(delete(Processing))
    await session_db.execute(delete(Resume))
    await session_db.execute(delete(Requirement))
    await session_db.execute(delete(OutboxMessage))
    await session_db.execute(delete(ProcessedMessage))
    await session_db.execute(delete(User))
    await session_db.commit()


@pytest_asyncio.fixture(scope="function", autouse=True)
async def clearing_redis(fake_redis_client):
    """Очищает Redis перед каждым тестом."""
    await fake_redis_client.flushall()
