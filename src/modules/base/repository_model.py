from typing import Any, Generic, List, Type, Union

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.inspection import inspect

from src.modules.base.database_model import DTOType, ModelType


class BaseRepository(Generic[ModelType]):
    def __init__(self, session: AsyncSession, model: Type[ModelType]):
        self.session = session
        self.model = model

    def add(self, data: Union[DTOType, dict]) -> ModelType:
        if isinstance(data, dict):
            instance = self.model(**data)
        elif hasattr(data, "model_dump"):
            instance = self.model(**data.model_dump())
        else:
            instance = self.model(**dict(data))
        self.session.add(instance)
        return instance

    def _get_pk_column(self, model: Type[ModelType]):
        pk_col = getattr(model, "id", None)
        if pk_col is None:
            mapper = inspect(model, raiseerr=False)
            if mapper and mapper.primary_key:
                pk_col = mapper.primary_key[0]
        if pk_col is None:
            raise RuntimeError(f"Model {model.__name__} has no primary key")
        return pk_col

    async def get_by_id(self, obj_id: int) -> ModelType | None:
        pk_col = self._get_pk_column(self.model)
        stmt = select(self.model).where(pk_col == obj_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_ids(self, obj_ids: List[int]) -> List[ModelType]:
        if not obj_ids:
            return []
        pk_col = self._get_pk_column(self.model)
        stmt = select(self.model).where(pk_col.in_(obj_ids))
        result = await self.session.execute(stmt)
        return list(result.scalars().all())

    async def delete_by_id(self, obj_id: int) -> bool:
        pk_col = self._get_pk_column(self.model)
        stmt = delete(self.model).where(pk_col == obj_id)
        result = await self.session.execute(stmt)
        return (result.rowcount or 0) > 0

    async def delete_by_ids(self, obj_ids: List[int]) -> int:
        if not obj_ids:
            return 0
        pk_col = self._get_pk_column(self.model)
        stmt = delete(self.model).where(pk_col.in_(obj_ids))
        result = await self.session.execute(stmt)
        return int(result.rowcount or 0)

    async def count(self, **filters: Any) -> int:
        stmt = select(func.count()).select_from(self.model)
        for key, value in filters.items():
            stmt = stmt.where(getattr(self.model, key) == value)
        result = await self.session.execute(stmt)
        return int(result.scalar_one())

    async def exists(self, **filters: Any) -> bool:
        return await self.count(**filters) > 0

    async def get_all(self, skip: int = 0, limit: int = 100) -> List[ModelType]:
        stmt = select(self.model).offset(skip).limit(limit)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
