from typing import List

from src.modules.base.orm_dto import ORMDTO


class LegacyRequirementResponseDTO(ORMDTO):
    requirement_id: int
    user_id: int
    requirement: str


class LegacyResumeResponseDTO(ORMDTO):
    resume_id: int
    user_id: int
    requirement_id: int
    resume: str


class LegacyStartProcessingResponseDTO(ORMDTO):
    processing_id: int
    status: str


class LegacyDeleteProcessingResponseDTO(ORMDTO):
    processing_ids: List[int]


class LegacyDeleteResumeResponseDTO(LegacyDeleteProcessingResponseDTO):
    resume_ids: List[int]


class LegacyDeleteRequirementsResponseDTO(LegacyDeleteResumeResponseDTO):
    requirement_ids: List[int]
