from typing import List, Optional

from fastapi import UploadFile

from src.core.config import Config
from src.modules.base.exception import ContentTooLong
from src.modules.base.orm_dto import PaginatedResponse
from src.modules.base.unit_of_work import IUnitOfWork
from src.modules.check_permission.depends import ensure_owner
from src.modules.documents.service import DocumentService
from src.modules.events.models_dto import ResumeCreatedEvent, ResumeDeletedEvent
from src.modules.requirements.exception import RequirementNotFound
from src.modules.resumes.exception import ResumeNotFound
from src.modules.resumes.models_dto import (
    CreateResumeDTO,
    DeleteResumeResponseDTO,
    ResumeResponseDTO,
)


class ResumesService:
    def __init__(
        self,
        uow: IUnitOfWork,
        config: Config,
        document_service: DocumentService,
    ):
        self.uow = uow
        self.config = config
        self.document_service = document_service

    def _validate_length(self, content: str) -> None:
        if len(content) > self.config.uploads.max_resume_chars:
            raise ContentTooLong(self.config.uploads.max_resume_chars)

    async def create_resume(
        self,
        user_id: int,
        requirement_id: int,
        resume: str,
    ) -> ResumeResponseDTO:
        self._validate_length(resume)

        requirement = await self.uow.requirements.get_by_id(requirement_id)
        if requirement is None:
            raise RequirementNotFound()
        ensure_owner(requirement.user_id, user_id)

        resume_orm = self.uow.resumes.add(
            CreateResumeDTO(
                user_id=user_id,
                requirement_id=requirement_id,
                resume=resume,
            )
        )
        await self.uow.flush()

        event = ResumeCreatedEvent.model_validate(resume_orm)
        self.uow.outbox.add_event(
            topic=self.config.kafka.resume_created,
            payload=event.model_dump(mode="json"),
            key=str(user_id),
        )

        await self.uow.commit()
        await self.uow.refresh(resume_orm)
        return ResumeResponseDTO.model_validate(resume_orm)

    async def create_resume_from_file(
        self,
        user_id: int,
        requirement_id: int,
        file: UploadFile,
    ) -> ResumeResponseDTO:
        document = await self.document_service.extract_from_upload(file)
        return await self.create_resume(
            user_id=user_id,
            requirement_id=requirement_id,
            resume=document.text,
        )

    async def list_resumes(
        self,
        user_id: int,
        skip: int = 0,
        limit: int = 20,
        requirement_id: Optional[int] = None,
    ) -> PaginatedResponse[ResumeResponseDTO]:
        items = await self.uow.resumes.get_by_user_id(
            user_id=user_id,
            skip=skip,
            limit=limit,
            requirement_id=requirement_id,
        )
        total = await self.uow.resumes.count_by_user_id(
            user_id=user_id,
            requirement_id=requirement_id,
        )
        return PaginatedResponse[ResumeResponseDTO](
            items=[ResumeResponseDTO.model_validate(item) for item in items],
            total=total,
            skip=skip,
            limit=limit,
        )

    async def get_resume(
        self,
        resume_id: int,
        user_id: int,
    ) -> ResumeResponseDTO:
        resume = await self.uow.resumes.get_by_id(resume_id)
        if resume is None:
            raise ResumeNotFound()
        ensure_owner(resume.user_id, user_id)
        return ResumeResponseDTO.model_validate(resume)

    async def delete_resumes(
        self,
        resume_ids: List[int],
        user_id: int,
    ) -> DeleteResumeResponseDTO:
        unique_ids = list(dict.fromkeys(resume_ids))
        resumes = await self.uow.resumes.get_by_ids(unique_ids)

        found_ids = {item.resume_id for item in resumes}
        missing_ids = [item for item in unique_ids if item not in found_ids]
        if missing_ids:
            raise ResumeNotFound(
                f"Resumes not found: {', '.join(map(str, missing_ids))}"
            )

        for resume in resumes:
            ensure_owner(resume.user_id, user_id)

        requirement_ids = list(
            dict.fromkeys(resume.requirement_id for resume in resumes)
        )
        processing_ids = await self.uow.resumes.get_processing_ids(unique_ids)

        if processing_ids:
            await self.uow.processing.delete_by_ids(processing_ids)
        await self.uow.resumes.delete_by_ids(unique_ids)

        event = ResumeDeletedEvent(
            resume_ids=unique_ids,
            processing_ids=processing_ids,
            requirement_ids=requirement_ids,
        )
        self.uow.outbox.add_event(
            topic=self.config.kafka.resume_deleted,
            payload=event.model_dump(mode="json"),
            key=str(user_id),
        )

        await self.uow.commit()
        return DeleteResumeResponseDTO(
            resume_ids=unique_ids,
            processing_ids=processing_ids,
        )
