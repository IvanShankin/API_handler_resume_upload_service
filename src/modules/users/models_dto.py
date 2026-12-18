from datetime import datetime
from typing import Optional

from pydantic import BaseModel

from src.modules.base.orm_dto import ORMDTO


class UserDTO(ORMDTO):
    user_id: int
    username: Optional[str] = None
    full_name: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None


class UserResponseDTO(UserDTO):
    pass


class CreateUserDTO(BaseModel):
    user_id: int
    username: Optional[str] = None
    full_name: Optional[str] = None
    created_at: Optional[datetime] = None
