from typing import List, Optional

from src.core.config import Config
from src.modules.base.orm_dto import PaginatedResponse
from src.modules.base.unit_of_work import IUnitOfWork
from src.modules.check_permission.depends import ensure_owner
from src.modules.events.models_dto import (
    ProcessingDeletedEvent,
    ProcessingRequestedEvent,
)
from src.modules.processing.cache_service import ProcessingCacheService
from src.modules.processing.exception import (
    ProcessingBlocked,
    ProcessingLimitExceeded,
    ProcessingNotFound,
)
from src.modules.processing.models_dto import (
    CreateProcessingDTO,
    DeleteProcessingResponseDTO,
    ProcessingResponseDTO,
    StartProcessingResponseDTO,
)
from src.modules.requirements.exception import RequirementNotFound
from src.modules.resumes.exception import ResumeNotFound
from src.modules.users.exception import UserNotFound


class ProcessingService:
    def __init__(
        self,
        uow: IUnitOfWork,
        config: Config,
        cache_service: ProcessingCacheService,
    ):
        self.uow = uow
        self.config = config
        self.cache_service = cache_service

    async def start_processing(
        self,
        resume_id: int,
        user_id: int,
    ) -> StartProcessingResponseDTO:
        if await self.cache_service.is_blocked(user_id):
            raise ProcessingBlocked()

        # Блокировка строки пользователя сериализует параллельные запуски
        # и делает проверку лимита конкурентно-безопасной.
        user = await self.uow.users.get_for_update(user_id)
        if user is None:
            raise UserNotFound()

        if await self.cache_service.is_blocked(user_id):
            raise ProcessingBlocked()

        active_count = await self.uow.processing.count_by_user_id(user_id)
        if active_count >= self.config.uploads.max_active_processing:
            await self.cache_service.set_block(user_id)
            raise ProcessingLimitExceeded()

        resume = await self.uow.resumes.get_by_id(resume_id)
        if resume is None:
            raise ResumeNotFound()
        ensure_owner(resume.user_id, user_id)

        requirement = await self.uow.requirements.get_by_id(resume.requirement_id)
        if requirement is None:
            raise RequirementNotFound()

        processing = self.uow.processing.add(
            CreateProcessingDTO(
                requirement_id=resume.requirement_id,
                resume_id=resume.resume_id,
                user_id=user_id,
            )
        )
        await self.uow.flush()

        event = ProcessingRequestedEvent(
            processing_id=processing.processing_id,
            resume_id=resume.resume_id,
            requirement_id=resume.requirement_id,
            user_id=user_id,
            resume=resume.resume,
            requirement=requirement.requirement,
        )
        self.uow.outbox.add_event(
            topic=self.config.kafka.processing_requested,
            payload=event.model_dump(mode="json"),
            key=str(user_id),
        )

        await self.uow.commit()
        return StartProcessingResponseDTO(
            processing_id=processing.processing_id,
            status="Processing started",
        )

    async def list_processing(
        self,
        user_id: int,
        skip: int = 0,
        limit: int = 20,
        resume_id: Optional[int] = None,
    ) -> PaginatedResponse[ProcessingResponseDTO]:
        items = await self.uow.processing.get_by_user_id(
            user_id=user_id,
            skip=skip,
            limit=limit,
            resume_id=resume_id,
        )
        total = await self.uow.processing.count_by_user_id(
            user_id=user_id,
            resume_id=resume_id,
        )
        return PaginatedResponse[ProcessingResponseDTO](
            items=[ProcessingResponseDTO.model_validate(item) for item in items],
            total=total,
            skip=skip,
            limit=limit,
        )

    async def get_processing(
        self,
        processing_id: int,
        user_id: int,
    ) -> ProcessingResponseDTO:
        processing = await self.uow.processing.get_by_id(processing_id)
        if processing is None:
            raise ProcessingNotFound()
        ensure_owner(processing.user_id, user_id)
        return ProcessingResponseDTO.model_validate(processing)

    async def delete_processing(
        self,
        processing_ids: List[int],
        user_id: int,
    ) -> DeleteProcessingResponseDTO:
        unique_ids = list(dict.fromkeys(processing_ids))
        processing = await self.uow.processing.get_by_ids(unique_ids)

        found_ids = {item.processing_id for item in processing}
        missing_ids = [item for item in unique_ids if item not in found_ids]
        if missing_ids:
            raise ProcessingNotFound(
                f"Processing not found: {', '.join(map(str, missing_ids))}"
            )

        for item in processing:
            ensure_owner(item.user_id, user_id)

        resume_ids = list(dict.fromkeys(item.resume_id for item in processing))
        await self.uow.processing.delete_by_ids(unique_ids)

        event = ProcessingDeletedEvent(
            processing_ids=unique_ids,
            resume_ids=resume_ids,
        )
        self.uow.outbox.add_event(
            topic=self.config.kafka.processing_deleted,
            payload=event.model_dump(mode="json"),
            key=str(user_id),
        )

        await self.uow.commit()
        return DeleteProcessingResponseDTO(processing_ids=unique_ids)
