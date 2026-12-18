from fastapi import APIRouter, Depends, File, Query, Request, UploadFile, status

from src.core.rate_limit import limiter
from src.modules.auth.depends import get_current_user
from src.modules.base.orm_dto import PaginatedResponse
from src.modules.requirements.depends import get_requirement_service
from src.modules.requirements.models_dto import (
    CreateRequirementRequestDTO,
    DeleteRequirementsRequestDTO,
    DeleteRequirementsResponseDTO,
    RequirementResponseDTO,
)
from src.modules.requirements.service import RequirementsService
from src.modules.users.models_dto import UserDTO

router = APIRouter(prefix="/requirements", tags=["Requirements"])


@router.post(
    "/text",
    response_model=RequirementResponseDTO,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("60/minute")
async def create_requirement_text(
    request: Request,
    data: CreateRequirementRequestDTO,
    current_user: UserDTO = Depends(get_current_user),
    requirement_service: RequirementsService = Depends(get_requirement_service),
) -> RequirementResponseDTO:
    return await requirement_service.create_requirement(
        user_id=current_user.user_id,
        requirement=data.requirement,
    )


@router.post(
    "/file",
    response_model=RequirementResponseDTO,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("30/minute")
async def create_requirement_file(
    request: Request,
    file: UploadFile = File(...),
    current_user: UserDTO = Depends(get_current_user),
    requirement_service: RequirementsService = Depends(get_requirement_service),
) -> RequirementResponseDTO:
    return await requirement_service.create_requirement_from_file(
        user_id=current_user.user_id,
        file=file,
    )


@router.get(
    "",
    response_model=PaginatedResponse[RequirementResponseDTO],
    status_code=status.HTTP_200_OK,
)
async def list_requirements(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    current_user: UserDTO = Depends(get_current_user),
    requirement_service: RequirementsService = Depends(get_requirement_service),
) -> PaginatedResponse[RequirementResponseDTO]:
    return await requirement_service.list_requirements(
        user_id=current_user.user_id,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/{requirement_id}",
    response_model=RequirementResponseDTO,
    status_code=status.HTTP_200_OK,
)
async def get_requirement(
    requirement_id: int,
    current_user: UserDTO = Depends(get_current_user),
    requirement_service: RequirementsService = Depends(get_requirement_service),
) -> RequirementResponseDTO:
    return await requirement_service.get_requirement(
        requirement_id=requirement_id,
        user_id=current_user.user_id,
    )


@router.delete(
    "",
    response_model=DeleteRequirementsResponseDTO,
    status_code=status.HTTP_200_OK,
)
async def delete_requirements(
    data: DeleteRequirementsRequestDTO,
    current_user: UserDTO = Depends(get_current_user),
    requirement_service: RequirementsService = Depends(get_requirement_service),
) -> DeleteRequirementsResponseDTO:
    return await requirement_service.delete_requirements(
        requirement_ids=data.requirement_ids,
        user_id=current_user.user_id,
    )
