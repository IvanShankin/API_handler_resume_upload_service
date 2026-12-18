from typing import TypeVar

from pydantic import BaseModel

from src.core.database.database import Base

ModelType = TypeVar("ModelType", bound=Base)
DTOType = TypeVar("DTOType", bound=BaseModel)
