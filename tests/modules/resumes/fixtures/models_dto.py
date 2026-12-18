from typing import Optional

from pydantic import BaseModel


class CreateResumeFixtureDTO(BaseModel):
    user_id: int
    requirement_id: int
    resume: Optional[str] = None
