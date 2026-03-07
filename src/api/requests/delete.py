from fastapi import APIRouter, Depends

from src.api.depends.dependency_provider import get_current_user
from src.schemas.request import DeleteProcessingRequest, DeleteRequirementsRequest, DeleteResumeRequest
from src.schemas.response import DeleteProcessingResponse, DeleteResumeResponse, DeleteRequirementsResponse
from src.database.models import Users
from src.service.processing import ProcessingService, get_processing_service
from src.service.requirements import RequirementService, get_requirement_service
from src.service.resumes import ResumeService, get_resume_service

router = APIRouter(prefix="/upload")


@router.delete(
    '/delete_processing',
    response_model=DeleteProcessingResponse,
    description="Удалит только указанные обработки"
)
async def delete_processing(
    data: DeleteProcessingRequest,
    current_user: Users = Depends(get_current_user),
    processing_service: ProcessingService = Depends(get_processing_service)
):
    return await processing_service.delete_processing(
        processing_ids=data.processing_ids,
        user_id=current_user.user_id,
    )


@router.delete(
    "/delete_resumes",
    response_model=DeleteResumeResponse,
    description="Удалит резюме и все обработки связанные с ним"
)
async def delete_resume(
    data: DeleteResumeRequest,
    current_user: Users = Depends(get_current_user),
    resume_service: ResumeService = Depends(get_resume_service)
):
    return await resume_service.delete_resume(
        resume_ids=data.resume_ids,
        user_id=current_user.user_id,
    )


@router.delete(
    '/delete_requirements',
    response_model=DeleteRequirementsResponse,
    description="Удалит требование, резюме и все резюме связанные с ним"
)
async def delete_requirements(
    data: DeleteRequirementsRequest,
    current_user: Users = Depends(get_current_user),
    requirement_service: RequirementService = Depends(get_requirement_service)
):
    return await requirement_service.delete_requirement(
        requirement_ids=data.requirement_ids,
        user_id=current_user.user_id,
    )