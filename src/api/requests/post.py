from fastapi import APIRouter, Depends, Form
from fastapi import UploadFile, File

from src.api.depends.dependency_provider import get_current_user
from src.schemas.request import RequirementsRequest, ResumeRequest, StartProcessingRequest
from src.schemas.response import RequirementsOut, ResumeOut, StartProcessingOut
from src.database.models import Users
from src.service.processing import get_processing_service, ProcessingService
from src.service.requirements import get_requirement_service, RequirementService
from src.service.resumes import get_resume_service, ResumeService


router = APIRouter(prefix="/upload")


@router.post('/create_requirement/text', response_model=RequirementsOut)
async def create_requirements_text(
    data: RequirementsRequest,
    current_user: Users = Depends(get_current_user),
    requirement_service: RequirementService = Depends(get_requirement_service),
):
    return await requirement_service.create_requirement(current_user.user_id, data.requirement)


@router.post('/create_requirement/file', response_model=RequirementsOut)
async def create_requirements_file(
    file: UploadFile = File(..., max_size=10_000_000),  # 10MB лимит
    current_user: Users = Depends(get_current_user),
    requirement_service: RequirementService = Depends(get_requirement_service),
):
    return await requirement_service.create_requirement_through_file(file=file, user_id=current_user.user_id)


@router.post('/create_resume/text', response_model=ResumeOut)
async def create_resume_text(
    data: ResumeRequest,
    current_user: Users = Depends(get_current_user),
    resume_service: ResumeService = Depends(get_resume_service)
):
    return await resume_service.create_resume(
        requirement_id=data.requirement_id,
        user_id=current_user.user_id,
        resume=data.resume
    )


@router.post('/create_resume/file', response_model=ResumeOut)
async def create_resume_file(
    requirement_id: int = Form(...),
    file: UploadFile = File(..., max_size=10_000_000),  # 10MB лимит
    current_user: Users = Depends(get_current_user),
    resume_service: ResumeService = Depends(get_resume_service)
):
    return await resume_service.create_resume_through_file(
        file=file,
        requirement_id=requirement_id,
        user_id=current_user.user_id,
    )


@router.post('/start_processing', response_model=StartProcessingOut)
async def start_processing(
    data: StartProcessingRequest,
    current_user: Users = Depends(get_current_user),
    processing_service: ProcessingService = Depends(get_processing_service)
):
    return await processing_service.start_processing(resume_id=data.resume_id, user_id=current_user.user_id)

