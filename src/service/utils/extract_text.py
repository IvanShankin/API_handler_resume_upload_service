import pymupdf as fitz
from docx import Document
from io import BytesIO
from fastapi import UploadFile

from src.exeptions.service_exc import CorruptedFile


async def extract_text_from_file(file: UploadFile, extensions: str) -> str:
    """
    :except CorruptedFile: Повреждённый файл
    """
    try:
        if extensions == '.pdf':
            content = await file.read()
            doc = fitz.open(stream=content, filetype="pdf")
            text = ""
            for page in doc:
                page_text = page.get_text()
                text += ' '.join(line.strip() for line in page_text.splitlines() if line.strip())
            await file.seek(0)# Важно: перемотка файла для возможного повторного чтения
            return text
        elif extensions == '.docx':
            content = await file.read()
            doc = Document(BytesIO(content))  # Используем BytesIO как файлоподобный объект
            await file.seek(0)
            text = "\n".join([paragraph.text for paragraph in doc.paragraphs])
            return text
        else:
            return (await file.read()).decode('utf-8')
    except Exception:
        raise CorruptedFile()