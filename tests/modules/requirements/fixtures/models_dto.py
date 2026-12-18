from typing import Optional

from pydantic import BaseModel


class CreateRequirementFixtureDTO(BaseModel):
    user_id: int
    requirement: Optional[str] = None
