from typing import Optional

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile, status

from src.core.rate_limit import limiter
from src.modules.auth.depends import get_current_user
from src.modules.base.orm_dto import PaginatedResponse
from src.modules.resumes.depends import get_resume_service
from src.modules.resumes.models_dto import (
    CreateResumeRequestDTO,
    DeleteResumeRequestDTO,
    DeleteResumeResponseDTO,
    ResumeResponseDTO,
)
from src.modules.resumes.service import ResumesService
from src.modules.users.models_dto import UserDTO

router = APIRouter(prefix="/resumes", tags=["Resumes"])


@router.post(
    "/text",
    response_model=ResumeResponseDTO,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("60/minute")
async def create_resume_text(
    request: Request,
    data: CreateResumeRequestDTO,
    current_user: UserDTO = Depends(get_current_user),
    resume_service: ResumesService = Depends(get_resume_service),
) -> ResumeResponseDTO:
    return await resume_service.create_resume(
        user_id=current_user.user_id,
        requirement_id=data.requirement_id,
        resume=data.resume,
    )


@router.post(
    "/file",
    response_model=ResumeResponseDTO,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("30/minute")
async def create_resume_file(
    request: Request,
    requirement_id: int = Form(...),
    file: UploadFile = File(...),
    current_user: UserDTO = Depends(get_current_user),
    resume_service: ResumesService = Depends(get_resume_service),
) -> ResumeResponseDTO:
    return await resume_service.create_resume_from_file(
        user_id=current_user.user_id,
        requirement_id=requirement_id,
        file=file,
    )


@router.get(
    "",
    response_model=PaginatedResponse[ResumeResponseDTO],
    status_code=status.HTTP_200_OK,
)
async def list_resumes(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    requirement_id: Optional[int] = Query(None),
    current_user: UserDTO = Depends(get_current_user),
    resume_service: ResumesService = Depends(get_resume_service),
) -> PaginatedResponse[ResumeResponseDTO]:
    return await resume_service.list_resumes(
        user_id=current_user.user_id,
        skip=skip,
        limit=limit,
        requirement_id=requirement_id,
    )


@router.get(
    "/{resume_id}",
    response_model=ResumeResponseDTO,
    status_code=status.HTTP_200_OK,
)
async def get_resume(
    resume_id: int,
    current_user: UserDTO = Depends(get_current_user),
    resume_service: ResumesService = Depends(get_resume_service),
) -> ResumeResponseDTO:
    return await resume_service.get_resume(
        resume_id=resume_id,
        user_id=current_user.user_id,
    )


@router.delete(
    "",
    response_model=DeleteResumeResponseDTO,
    status_code=status.HTTP_200_OK,
)
async def delete_resumes(
    data: DeleteResumeRequestDTO,
    current_user: UserDTO = Depends(get_current_user),
    resume_service: ResumesService = Depends(get_resume_service),
) -> DeleteResumeResponseDTO:
    return await resume_service.delete_resumes(
        resume_ids=data.resume_ids,
        user_id=current_user.user_id,
    )
