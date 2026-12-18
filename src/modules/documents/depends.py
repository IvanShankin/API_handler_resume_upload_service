from fastapi import Depends

from src.core.config import Config
from src.modules.depends import get_config
from src.modules.documents.service import DocumentService


def get_document_service(
    config: Config = Depends(get_config),
) -> DocumentService:
    return DocumentService(config=config)
