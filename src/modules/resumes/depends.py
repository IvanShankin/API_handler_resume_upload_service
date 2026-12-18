from fastapi import Depends

from src.core.config import Config
from src.modules.base.unit_of_work import IUnitOfWork
from src.modules.depends import get_config, get_uow
from src.modules.documents.depends import get_document_service
from src.modules.documents.service import DocumentService
from src.modules.resumes.service import ResumesService


def get_resume_service(
    uow: IUnitOfWork = Depends(get_uow),
    config: Config = Depends(get_config),
    document_service: DocumentService = Depends(get_document_service),
) -> ResumesService:
    return ResumesService(
        uow=uow,
        config=config,
        document_service=document_service,
    )
