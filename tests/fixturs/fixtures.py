from typing import AsyncGenerator

import fakeredis
import pytest
import pytest_asyncio
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

from src.core.config import Config, create_config
from src.core.database.database import get_db
from src.modules.api.app import init_fastapi_app
from src.modules.base.unit_of_work import SqlAlchemyUnitOfWork
from src.modules.depends import (
    get_config,
    get_event_producer,
    get_redis,
    get_session_factory,
    get_uow,
)
from src.modules.events.service import OutboxDispatcherService
from tests.helpers.fake_services import KafkaTestProducer


@pytest.fixture(scope="session")
def config_fix() -> Config:
    return create_config(postscript_for_paths="_test")


@pytest_asyncio.fixture(scope="function")
async def test_engine(config_fix: Config):
    engine = create_async_engine(
        config_fix.db_connection.sql_db_url,
        poolclass=NullPool,
    )
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture(scope="function")
async def test_session_factory(test_engine):
    return async_sessionmaker(
        bind=test_engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )


@pytest_asyncio.fixture(scope="function")
async def session_db(test_session_factory) -> AsyncGenerator[AsyncSession, None]:
    async with test_session_factory() as session:
        yield session


@pytest.fixture(scope="function")
def fake_redis_client():
    return fakeredis.aioredis.FakeRedis(decode_responses=True)


@pytest.fixture(scope="function")
def fake_kafka_producer(config_fix: Config) -> KafkaTestProducer:
    return KafkaTestProducer(config=config_fix)


@pytest_asyncio.fixture(scope="function")
async def app_fastapi(
    config_fix: Config,
    fake_redis_client,
    fake_kafka_producer: KafkaTestProducer,
) -> AsyncGenerator[FastAPI, None]:
    app = init_fastapi_app(config=config_fix)
    app.state.config = config_fix
    app.state.redis = fake_redis_client
    app.state.event_producer = fake_kafka_producer
    yield app


@pytest_asyncio.fixture(scope="function")
async def client_for_tests(
    app_fastapi: FastAPI,
    config_fix: Config,
    test_session_factory,
    fake_redis_client,
    fake_kafka_producer: KafkaTestProducer,
) -> AsyncGenerator[AsyncClient, None]:
    async def override_get_uow():
        async with SqlAlchemyUnitOfWork(
            session_factory=test_session_factory
        ) as uow:
            yield uow

    async def override_get_db():
        async with test_session_factory() as session:
            yield session

    app_fastapi.dependency_overrides[get_config] = lambda: config_fix
    app_fastapi.dependency_overrides[get_redis] = lambda: fake_redis_client
    app_fastapi.dependency_overrides[get_event_producer] = lambda: fake_kafka_producer
    app_fastapi.dependency_overrides[get_session_factory] = lambda: test_session_factory
    app_fastapi.dependency_overrides[get_uow] = override_get_uow
    app_fastapi.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(
        transport=ASGITransport(app=app_fastapi),
        base_url="http://test",
    ) as client:
        yield client


@pytest_asyncio.fixture(scope="function")
async def dispatch_outbox(
    config_fix: Config,
    fake_kafka_producer: KafkaTestProducer,
    test_session_factory,
):
    dispatcher = OutboxDispatcherService(
        config=config_fix,
        producer=fake_kafka_producer,
        session_factory=test_session_factory,
    )

    async def _dispatch() -> int:
        return await dispatcher.dispatch_once()

    return _dispatch
