from typing import AsyncIterator

from fastapi import Request
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from src.core.config import Config
from src.modules.base.unit_of_work import IUnitOfWork, SqlAlchemyUnitOfWork
from src.modules.events.producer import EventProducer


def get_config(request: Request) -> Config:
    """Возвращает конфигурацию приложения из app.state."""
    return request.app.state.config


def get_redis(request: Request) -> Redis:
    """Возвращает клиент Redis из app.state."""
    return request.app.state.redis


def get_event_producer(request: Request) -> EventProducer:
    """Возвращает Kafka продюсер из app.state."""
    return request.app.state.event_producer


def get_session_factory(request: Request) -> async_sessionmaker[AsyncSession]:
    """Возвращает фабрику сессий БД приложения."""
    factory = getattr(request.app.state, "session_factory", None)
    if factory is not None:
        return factory
    return request.app.state.config.db_connection.session_local


async def get_uow(request: Request) -> AsyncIterator[IUnitOfWork]:
    """
    Фабрика Unit of Work на каждый запрос FastAPI.
    Управляет сессией, коммитом и откатом транзакции.
    """
    config: Config = request.app.state.config
    async with SqlAlchemyUnitOfWork(
        session_factory=config.db_connection.session_local
    ) as uow:
        yield uow
