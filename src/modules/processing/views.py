from typing import Optional

from fastapi import APIRouter, Depends, Query, Request, status

from src.core.rate_limit import limiter
from src.modules.auth.depends import get_current_user
from src.modules.base.orm_dto import PaginatedResponse
from src.modules.processing.depends import get_processing_service
from src.modules.processing.models_dto import (
    DeleteProcessingRequestDTO,
    DeleteProcessingResponseDTO,
    ProcessingResponseDTO,
    StartProcessingRequestDTO,
    StartProcessingResponseDTO,
)
from src.modules.processing.service import ProcessingService
from src.modules.users.models_dto import UserDTO

router = APIRouter(prefix="/processing", tags=["Processing"])


@router.post(
    "/start",
    response_model=StartProcessingResponseDTO,
    status_code=status.HTTP_202_ACCEPTED,
)
@limiter.limit("30/minute")
async def start_processing(
    request: Request,
    data: StartProcessingRequestDTO,
    current_user: UserDTO = Depends(get_current_user),
    processing_service: ProcessingService = Depends(get_processing_service),
) -> StartProcessingResponseDTO:
    """Ставит заявку на обработку в transactional outbox и Kafka."""
    return await processing_service.start_processing(
        resume_id=data.resume_id,
        user_id=current_user.user_id,
    )


@router.get(
    "",
    response_model=PaginatedResponse[ProcessingResponseDTO],
    status_code=status.HTTP_200_OK,
)
async def list_processing(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    resume_id: Optional[int] = Query(None),
    current_user: UserDTO = Depends(get_current_user),
    processing_service: ProcessingService = Depends(get_processing_service),
) -> PaginatedResponse[ProcessingResponseDTO]:
    return await processing_service.list_processing(
        user_id=current_user.user_id,
        skip=skip,
        limit=limit,
        resume_id=resume_id,
    )


@router.get(
    "/{processing_id}",
    response_model=ProcessingResponseDTO,
    status_code=status.HTTP_200_OK,
)
async def get_processing(
    processing_id: int,
    current_user: UserDTO = Depends(get_current_user),
    processing_service: ProcessingService = Depends(get_processing_service),
) -> ProcessingResponseDTO:
    return await processing_service.get_processing(
        processing_id=processing_id,
        user_id=current_user.user_id,
    )


@router.delete(
    "",
    response_model=DeleteProcessingResponseDTO,
    status_code=status.HTTP_200_OK,
)
async def delete_processing(
    data: DeleteProcessingRequestDTO,
    current_user: UserDTO = Depends(get_current_user),
    processing_service: ProcessingService = Depends(get_processing_service),
) -> DeleteProcessingResponseDTO:
    return await processing_service.delete_processing(
        processing_ids=data.processing_ids,
        user_id=current_user.user_id,
    )
