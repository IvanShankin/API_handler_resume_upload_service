from datetime import datetime
from typing import Any, List, Optional

from pydantic import BaseModel, ConfigDict

from src.modules.events.models import OutboxStatus

# ==================== Входящие события ====================


class UserCreatedEvent(BaseModel):
    user_id: int
    username: str
    full_name: str = ""
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# ==================== Исходящие события ====================


class RequirementCreatedEvent(BaseModel):
    requirement_id: int
    user_id: int
    requirement: str

    model_config = ConfigDict(from_attributes=True)


class ResumeCreatedEvent(BaseModel):
    resume_id: int
    user_id: int
    requirement_id: int
    resume: str

    model_config = ConfigDict(from_attributes=True)


class ProcessingRequestedEvent(BaseModel):
    processing_id: int
    resume_id: int
    requirement_id: int
    user_id: int
    resume: str
    requirement: str

    model_config = ConfigDict(from_attributes=True)


class ProcessingDeletedEvent(BaseModel):
    processing_ids: List[int]
    resume_ids: List[int]


class ResumeDeletedEvent(BaseModel):
    resume_ids: List[int]
    processing_ids: List[int]
    requirement_ids: List[int]


class RequirementDeletedEvent(BaseModel):
    requirement_ids: List[int]
    resume_ids: List[int]
    processing_ids: List[int]
    user_id: int


# ==================== Outbox / DLQ ====================


class OutboxMessageDTO(BaseModel):
    id: int
    event_id: str
    topic: str
    key: Optional[str] = None
    payload: dict
    status: OutboxStatus
    attempts: int
    last_error: Optional[str] = None
    created_at: datetime
    available_at: datetime
    published_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class DeadLetterEventDTO(BaseModel):
    original_topic: str
    original_partition: int
    original_offset: int
    key: Optional[str] = None
    payload: Any = None
    error: str
    attempts: int
    failed_at: datetime
