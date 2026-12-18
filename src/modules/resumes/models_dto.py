from datetime import datetime
from typing import List

from pydantic import BaseModel, Field

from src.modules.base.orm_dto import ORMDTO


class ResumeDTO(ORMDTO):
    resume_id: int
    user_id: int
    requirement_id: int
    resume: str
    created_at: datetime
    updated_at: datetime


class ResumeResponseDTO(ResumeDTO):
    pass


class CreateResumeDTO(BaseModel):
    user_id: int
    requirement_id: int
    resume: str


class CreateResumeRequestDTO(BaseModel):
    resume: str = Field(..., min_length=1)
    requirement_id: int


class DeleteResumeRequestDTO(BaseModel):
    resume_ids: List[int] = Field(..., min_length=1)


class DeleteResumeResponseDTO(BaseModel):
    resume_ids: List[int]
    processing_ids: List[int]
