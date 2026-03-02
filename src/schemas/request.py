from typing import List

from pydantic import BaseModel, Field, HttpUrl
from src.config import MAX_CHAR_REQUIREMENTS, MAX_CHAR_RESUME


class RequirementsRequest(BaseModel):
    requirements: str = Field(..., max_length=MAX_CHAR_REQUIREMENTS)

class ResumeRequest(BaseModel):
    resume: str = Field(..., max_length=MAX_CHAR_RESUME)
    requirement_id: int

class StartProcessingRequest(BaseModel):
    requirements_id: int
    resume_id: int
    callback_url: HttpUrl | None = None

class DeleteProcessingRequest(BaseModel):
    processings_ids: List[int]

class DeleteRequirementsRequest(BaseModel):
    requirements_ids: List[int]

class DeleteResumeRequest(BaseModel):
    resume_ids: List[int]