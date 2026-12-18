from typing import List

from fastapi import UploadFile

from src.core.config import Config
from src.modules.base.exception import ContentTooLong
from src.modules.base.orm_dto import PaginatedResponse
from src.modules.base.unit_of_work import IUnitOfWork
from src.modules.check_permission.depends import ensure_owner
from src.modules.documents.service import DocumentService
from src.modules.events.models_dto import (
    RequirementCreatedEvent,
    RequirementDeletedEvent,
)
from src.modules.requirements.exception import RequirementNotFound
from src.modules.requirements.models_dto import (
    CreateRequirementDTO,
    DeleteRequirementsResponseDTO,
    RequirementResponseDTO,
)


class RequirementsService:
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
        if len(content) > self.config.uploads.max_requirement_chars:
            raise ContentTooLong(self.config.uploads.max_requirement_chars)

    async def create_requirement(
        self,
        user_id: int,
        requirement: str,
    ) -> RequirementResponseDTO:
        self._validate_length(requirement)

        requirement_orm = self.uow.requirements.add(
            CreateRequirementDTO(user_id=user_id, requirement=requirement)
        )
        await self.uow.flush()

        event = RequirementCreatedEvent.model_validate(requirement_orm)
        self.uow.outbox.add_event(
            topic=self.config.kafka.requirement_created,
            payload=event.model_dump(mode="json"),
            key=str(user_id),
        )

        await self.uow.commit()
        await self.uow.refresh(requirement_orm)
        return RequirementResponseDTO.model_validate(requirement_orm)

    async def create_requirement_from_file(
        self,
        user_id: int,
        file: UploadFile,
    ) -> RequirementResponseDTO:
        document = await self.document_service.extract_from_upload(file)
        return await self.create_requirement(user_id=user_id, requirement=document.text)

    async def list_requirements(
        self,
        user_id: int,
        skip: int = 0,
        limit: int = 20,
    ) -> PaginatedResponse[RequirementResponseDTO]:
        items = await self.uow.requirements.get_by_user_id(
            user_id=user_id,
            skip=skip,
            limit=limit,
        )
        total = await self.uow.requirements.count_by_user_id(user_id)
        return PaginatedResponse[RequirementResponseDTO](
            items=[RequirementResponseDTO.model_validate(item) for item in items],
            total=total,
            skip=skip,
            limit=limit,
        )

    async def get_requirement(
        self,
        requirement_id: int,
        user_id: int,
    ) -> RequirementResponseDTO:
        requirement = await self.uow.requirements.get_by_id(requirement_id)
        if requirement is None:
            raise RequirementNotFound()
        ensure_owner(requirement.user_id, user_id)
        return RequirementResponseDTO.model_validate(requirement)

    async def delete_requirements(
        self,
        requirement_ids: List[int],
        user_id: int,
    ) -> DeleteRequirementsResponseDTO:
        unique_ids = list(dict.fromkeys(requirement_ids))
        requirements = await self.uow.requirements.get_by_ids(unique_ids)

        found_ids = {item.requirement_id for item in requirements}
        missing_ids = [item for item in unique_ids if item not in found_ids]
        if missing_ids:
            raise RequirementNotFound(
                f"Requirements not found: {', '.join(map(str, missing_ids))}"
            )

        for requirement in requirements:
            ensure_owner(requirement.user_id, user_id)

        resume_ids = await self.uow.requirements.get_resume_ids(unique_ids)
        processing_ids = await self.uow.requirements.get_processing_ids(unique_ids)

        if processing_ids:
            await self.uow.processing.delete_by_ids(processing_ids)
        if resume_ids:
            await self.uow.resumes.delete_by_ids(resume_ids)
        await self.uow.requirements.delete_by_ids(unique_ids)

        event = RequirementDeletedEvent(
            requirement_ids=unique_ids,
            resume_ids=resume_ids,
            processing_ids=processing_ids,
            user_id=user_id,
        )
        self.uow.outbox.add_event(
            topic=self.config.kafka.requirement_deleted,
            payload=event.model_dump(mode="json"),
            key=str(user_id),
        )

        await self.uow.commit()
        return DeleteRequirementsResponseDTO(
            requirement_ids=unique_ids,
            resume_ids=resume_ids,
            processing_ids=processing_ids,
        )
