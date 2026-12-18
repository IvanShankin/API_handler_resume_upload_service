import asyncio
from io import BytesIO
from pathlib import Path

import pymupdf as fitz
from docx import Document
from fastapi import UploadFile

from src.core.config import Config
from src.modules.documents.exception import (
    CorruptedFile,
    EmptyFile,
    FileTooLarge,
    InvalidFileFormat,
)
from src.modules.documents.models_dto import DocumentTextDTO


class DocumentService:
    """Извлечение текста из txt, docx и pdf без блокировки event loop."""

    def __init__(self, config: Config):
        self.config = config

    @staticmethod
    def _get_extension(filename: str) -> str:
        return Path(filename or "").suffix.lower()

    def _validate_extension(self, filename: str) -> str:
        extension = self._get_extension(filename)
        if extension not in self.config.uploads.allowed_extensions:
            raise InvalidFileFormat(self.config.uploads.allowed_extensions)
        return extension

    async def extract_from_upload(self, upload: UploadFile) -> DocumentTextDTO:
        filename = upload.filename or ""
        self._validate_extension(filename)
        max_size = self.config.uploads.max_file_size_bytes

        if upload.size is not None and upload.size > max_size:
            raise FileTooLarge(max_size)

        content = await upload.read(max_size + 1)
        return await self.extract(filename=filename, content=content)

    async def extract(self, filename: str, content: bytes) -> DocumentTextDTO:
        extension = self._validate_extension(filename)
        if not content:
            raise EmptyFile(filename)
        if len(content) > self.config.uploads.max_file_size_bytes:
            raise FileTooLarge(self.config.uploads.max_file_size_bytes)

        text = await asyncio.to_thread(self._extract_sync, extension, content)
        if not text or not text.strip():
            raise EmptyFile(filename)

        return DocumentTextDTO(filename=filename, extension=extension, text=text)

    @staticmethod
    def _extract_sync(extension: str, content: bytes) -> str:
        try:
            if extension == ".pdf":
                return DocumentService._extract_pdf(content)
            if extension == ".docx":
                return DocumentService._extract_docx(content)
            if extension == ".txt":
                return DocumentService._extract_txt(content)
            raise InvalidFileFormat([extension])
        except (InvalidFileFormat, EmptyFile):
            raise
        except Exception as exc:
            raise CorruptedFile(f"File is corrupted: {exc}") from exc

    @staticmethod
    def _extract_pdf(content: bytes) -> str:
        pages: list[str] = []
        with fitz.open(stream=content, filetype="pdf") as document:
            for page in document:
                page_text = page.get_text("text") or ""
                lines = [
                    " ".join(line.split())
                    for line in page_text.splitlines()
                    if line.strip()
                ]
                if lines:
                    pages.append("\n".join(lines))
        return "\n\n".join(pages)

    @staticmethod
    def _extract_docx(content: bytes) -> str:
        document = Document(BytesIO(content))
        parts: list[str] = [
            paragraph.text
            for paragraph in document.paragraphs
            if paragraph.text.strip()
        ]
        for table in document.tables:
            for row in table.rows:
                cells = [
                    cell.text.strip()
                    for cell in row.cells
                    if cell.text.strip()
                ]
                if cells:
                    parts.append(" | ".join(cells))
        return "\n".join(parts)

    @staticmethod
    def _extract_txt(content: bytes) -> str:
        for encoding in ("utf-8-sig", "cp1251"):
            try:
                return content.decode(encoding)
            except UnicodeDecodeError:
                continue
        raise CorruptedFile("Unable to decode text file")
