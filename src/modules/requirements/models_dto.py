from datetime import datetime
from typing import List

from pydantic import BaseModel, Field

from src.modules.base.orm_dto import ORMDTO


class RequirementDTO(ORMDTO):
    requirement_id: int
    user_id: int
    requirement: str
    created_at: datetime
    updated_at: datetime


class RequirementResponseDTO(RequirementDTO):
    pass


class CreateRequirementDTO(BaseModel):
    user_id: int
    requirement: str


class CreateRequirementRequestDTO(BaseModel):
    requirement: str = Field(..., min_length=1)


class DeleteRequirementsRequestDTO(BaseModel):
    requirement_ids: List[int] = Field(..., min_length=1)


class DeleteRequirementsResponseDTO(BaseModel):
    requirement_ids: List[int]
    resume_ids: List[int]
    processing_ids: List[int]
