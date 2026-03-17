from typing import List

from pydantic import BaseModel, ConfigDict


class UserOut(BaseModel):
    user_id: int


class RequirementsOut(BaseModel):
    requirement_id: int
    user_id: int
    requirement: str

    model_config = ConfigDict(from_attributes=True)


class ResumeOut(BaseModel):
    resume_id: int
    user_id: int
    requirement_id: int
    resume: str

    model_config = ConfigDict(from_attributes=True)


class StartProcessingOut(BaseModel):
    processing_id: int
    status: str

    model_config = ConfigDict(from_attributes=True)


class IsDeleteOut(BaseModel):
    is_deleted: bool


class DeleteProcessingResponse(BaseModel):
    processing_ids: List[int]


class DeleteResumeResponse(DeleteProcessingResponse):
    resume_ids: List[int]


class DeleteRequirementsResponse(DeleteResumeResponse):
    requirement_ids: List[int]