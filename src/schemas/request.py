from typing import List
from pydantic import BaseModel, Field


class RequirementsRequest(BaseModel):
    requirements: str = Field(..., max_length=10000)


class ResumeRequest(BaseModel):
    resume: str = Field(..., max_length=20000)
    requirement_id: int


class StartProcessingRequest(BaseModel):
    resume_id: int


class DeleteProcessingRequest(BaseModel):
    processing_ids: List[int]


class DeleteRequirementsRequest(BaseModel):
    requirement_ids: List[int]


class DeleteResumeRequest(BaseModel):
    resume_ids: List[int]