import pytest

from src.modules.documents.exception import (
    CorruptedFile,
    EmptyFile,
    FileTooLarge,
    InvalidFileFormat,
)
from src.modules.documents.service import DocumentService
from tests.helpers.functions import (
    make_docx_bytes,
    make_pdf_bytes,
    make_txt_bytes,
)


@pytest.mark.parametrize("encoding", ["utf-8", "cp1251"])
async def test_extract_txt_supports_unicode_encodings(config_fix, encoding):
    service = DocumentService(config_fix)
    content = "Требования к резюме"

    result = await service.extract(
        filename="document.txt",
        content=make_txt_bytes(content, encoding=encoding),
    )

    assert result.text == content
    assert result.extension == ".txt"


async def test_extract_docx_paragraphs_and_tables(config_fix):
    service = DocumentService(config_fix)
    content = make_docx_bytes(
        "Paragraph text",
        table=[["Cell A", "Cell B"]],
    )

    result = await service.extract(filename="document.docx", content=content)

    assert "Paragraph text" in result.text
    assert "Cell A | Cell B" in result.text


async def test_extract_pdf(config_fix):
    service = DocumentService(config_fix)
    content = make_pdf_bytes("Hello PDF document")

    result = await service.extract(filename="document.pdf", content=content)

    assert "Hello PDF document" in result.text


@pytest.mark.parametrize(
    "filename, content, exception_class",
    [
        ("document.doc", b"legacy", InvalidFileFormat),
        ("document.txt", b"", EmptyFile),
        ("document.txt", b"   \n", EmptyFile),
        ("document.pdf", b"not a pdf", CorruptedFile),
        ("document.docx", b"not a docx", CorruptedFile),
    ],
)
async def test_extract_validation_errors(
    config_fix,
    filename,
    content,
    exception_class,
):
    service = DocumentService(config_fix)

    with pytest.raises(exception_class):
        await service.extract(filename=filename, content=content)


async def test_extract_file_too_large(config_fix, monkeypatch):
    service = DocumentService(config_fix)
    monkeypatch.setattr(config_fix.uploads, "max_file_size_bytes", 5)

    with pytest.raises(FileTooLarge):
        await service.extract(filename="document.txt", content=b"1234567890")
