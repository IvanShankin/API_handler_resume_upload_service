from typing import Optional

from pydantic import BaseModel


class CreateUserFixtureDTO(BaseModel):
    user_id: Optional[int] = None
    username: Optional[str] = None
    full_name: Optional[str] = None
