from datetime import datetime
from typing import List

from pydantic import BaseModel, Field

from src.modules.base.orm_dto import ORMDTO


class ProcessingDTO(ORMDTO):
    processing_id: int
    requirement_id: int
    resume_id: int
    user_id: int
    created_at: datetime
    updated_at: datetime


class ProcessingResponseDTO(ProcessingDTO):
    pass


class CreateProcessingDTO(BaseModel):
    requirement_id: int
    resume_id: int
    user_id: int


class StartProcessingRequestDTO(BaseModel):
    resume_id: int


class StartProcessingResponseDTO(BaseModel):
    processing_id: int
    status: str


class DeleteProcessingRequestDTO(BaseModel):
    processing_ids: List[int] = Field(..., min_length=1)


class DeleteProcessingResponseDTO(BaseModel):
    processing_ids: List[int]
