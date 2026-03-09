from datetime import datetime
from typing import List

from pydantic import BaseModel, ConfigDict


# это для Consumer

class NewUser(BaseModel):
    user_id: int
    username: str
    full_name: str
    created_at: datetime


# это для Producer

class NewRequirement(BaseModel):
    requirement_id: int
    user_id: int
    requirement: str

    model_config = ConfigDict(from_attributes=True)


class NewResume(BaseModel):
    resume_id: int
    user_id: int
    requirement_id: int
    resume: str

    model_config = ConfigDict(from_attributes=True)


class NewProcessing(BaseModel):
    processing_id: int
    resume_id: int
    requirement_id: int
    user_id: int
    resume: str
    requirement: str

    model_config = ConfigDict(from_attributes=True)


class DeleteProcessing(BaseModel):
    processing_ids: List[int]
    resume_ids: List[int]


class DeleteResumes(BaseModel):
    resume_ids: List[int]
    processing_ids: List[int]
    requirement_ids: List[int]


class DeleteRequirements(BaseModel):
    requirement_ids: List[int]
    resume_ids: List[int]
    processing_ids: List[int]
    user_id: int
