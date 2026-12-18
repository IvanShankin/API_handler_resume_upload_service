from typing import AsyncIterator

from fastapi import Request
from sqlalchemy import inspect
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import declarative_base

Base_sqlalchemy = declarative_base()


class Base(Base_sqlalchemy):
    __abstract__ = True

    def to_dict(self) -> dict:
        """Преобразует в словарь все колонки у выбранного объекта."""
        return {
            column.key: getattr(self, column.key)
            for column in inspect(self).mapper.column_attrs
        }


async def get_db(request: Request) -> AsyncIterator[AsyncSession]:
    """Генератор сессии БД для FastAPI Depends."""
    config = request.app.state.config
    async_session_factory = config.db_connection.session_local
    async with async_session_factory() as session:
        yield session
