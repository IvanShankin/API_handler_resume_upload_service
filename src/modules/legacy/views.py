from fastapi import APIRouter, Depends, File, Form, Request, UploadFile, status

from src.core.rate_limit import limiter
from src.modules.auth.depends import get_current_user
from src.modules.legacy.models_dto import (
    LegacyDeleteProcessingResponseDTO,
    LegacyDeleteRequirementsResponseDTO,
    LegacyDeleteResumeResponseDTO,
    LegacyRequirementResponseDTO,
    LegacyResumeResponseDTO,
    LegacyStartProcessingResponseDTO,
)
from src.modules.processing.depends import get_processing_service
from src.modules.processing.models_dto import (
    DeleteProcessingRequestDTO,
    StartProcessingRequestDTO,
)
from src.modules.processing.service import ProcessingService
from src.modules.requirements.depends import get_requirement_service
from src.modules.requirements.models_dto import (
    CreateRequirementRequestDTO,
    DeleteRequirementsRequestDTO,
)
from src.modules.requirements.service import RequirementsService
from src.modules.resumes.depends import get_resume_service
from src.modules.resumes.models_dto import (
    CreateResumeRequestDTO,
    DeleteResumeRequestDTO,
)
from src.modules.resumes.service import ResumesService
from src.modules.users.models_dto import UserDTO

router = APIRouter(tags=["Legacy (deprecated)"])


@router.post(
    "/create_requirement/text",
    response_model=LegacyRequirementResponseDTO,
    status_code=status.HTTP_200_OK,
    deprecated=True,
    summary="[Legacy] Создать требование из текста",
)
@limiter.limit("60/minute")
async def legacy_create_requirement_text(
    request: Request,
    data: CreateRequirementRequestDTO,
    current_user: UserDTO = Depends(get_current_user),
    requirement_service: RequirementsService = Depends(get_requirement_service),
) -> LegacyRequirementResponseDTO:
    return await requirement_service.create_requirement(
        user_id=current_user.user_id,
        requirement=data.requirement,
    )


@router.post(
    "/create_requirement/file",
    response_model=LegacyRequirementResponseDTO,
    status_code=status.HTTP_200_OK,
    deprecated=True,
    summary="[Legacy] Создать требование из файла",
)
@limiter.limit("30/minute")
async def legacy_create_requirement_file(
    request: Request,
    file: UploadFile = File(...),
    current_user: UserDTO = Depends(get_current_user),
    requirement_service: RequirementsService = Depends(get_requirement_service),
) -> LegacyRequirementResponseDTO:
    return await requirement_service.create_requirement_from_file(
        user_id=current_user.user_id,
        file=file,
    )


@router.post(
    "/create_resume/text",
    response_model=LegacyResumeResponseDTO,
    status_code=status.HTTP_200_OK,
    deprecated=True,
    summary="[Legacy] Создать резюме из текста",
)
@limiter.limit("60/minute")
async def legacy_create_resume_text(
    request: Request,
    data: CreateResumeRequestDTO,
    current_user: UserDTO = Depends(get_current_user),
    resume_service: ResumesService = Depends(get_resume_service),
) -> LegacyResumeResponseDTO:
    return await resume_service.create_resume(
        user_id=current_user.user_id,
        requirement_id=data.requirement_id,
        resume=data.resume,
    )


@router.post(
    "/create_resume/file",
    response_model=LegacyResumeResponseDTO,
    status_code=status.HTTP_200_OK,
    deprecated=True,
    summary="[Legacy] Создать резюме из файла",
)
@limiter.limit("30/minute")
async def legacy_create_resume_file(
    request: Request,
    requirement_id: int = Form(...),
    file: UploadFile = File(...),
    current_user: UserDTO = Depends(get_current_user),
    resume_service: ResumesService = Depends(get_resume_service),
) -> LegacyResumeResponseDTO:
    return await resume_service.create_resume_from_file(
        user_id=current_user.user_id,
        requirement_id=requirement_id,
        file=file,
    )


@router.post(
    "/start_processing",
    response_model=LegacyStartProcessingResponseDTO,
    status_code=status.HTTP_200_OK,
    deprecated=True,
    summary="[Legacy] Запустить обработку",
)
@limiter.limit("30/minute")
async def legacy_start_processing(
    request: Request,
    data: StartProcessingRequestDTO,
    current_user: UserDTO = Depends(get_current_user),
    processing_service: ProcessingService = Depends(get_processing_service),
) -> LegacyStartProcessingResponseDTO:
    return await processing_service.start_processing(
        resume_id=data.resume_id,
        user_id=current_user.user_id,
    )


@router.delete(
    "/delete_processing",
    response_model=LegacyDeleteProcessingResponseDTO,
    status_code=status.HTTP_200_OK,
    deprecated=True,
    summary="[Legacy] Удалить обработки",
)
async def legacy_delete_processing(
    data: DeleteProcessingRequestDTO,
    current_user: UserDTO = Depends(get_current_user),
    processing_service: ProcessingService = Depends(get_processing_service),
) -> LegacyDeleteProcessingResponseDTO:
    return await processing_service.delete_processing(
        processing_ids=data.processing_ids,
        user_id=current_user.user_id,
    )


@router.delete(
    "/delete_resumes",
    response_model=LegacyDeleteResumeResponseDTO,
    status_code=status.HTTP_200_OK,
    deprecated=True,
    summary="[Legacy] Удалить резюме",
)
async def legacy_delete_resumes(
    data: DeleteResumeRequestDTO,
    current_user: UserDTO = Depends(get_current_user),
    resume_service: ResumesService = Depends(get_resume_service),
) -> LegacyDeleteResumeResponseDTO:
    return await resume_service.delete_resumes(
        resume_ids=data.resume_ids,
        user_id=current_user.user_id,
    )


@router.delete(
    "/delete_requirements",
    response_model=LegacyDeleteRequirementsResponseDTO,
    status_code=status.HTTP_200_OK,
    deprecated=True,
    summary="[Legacy] Удалить требования",
)
async def legacy_delete_requirements(
    data: DeleteRequirementsRequestDTO,
    current_user: UserDTO = Depends(get_current_user),
    requirement_service: RequirementsService = Depends(get_requirement_service),
) -> LegacyDeleteRequirementsResponseDTO:
    return await requirement_service.delete_requirements(
        requirement_ids=data.requirement_ids,
        user_id=current_user.user_id,
    )
