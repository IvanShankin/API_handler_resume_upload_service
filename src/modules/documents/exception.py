from typing import Optional

from src.modules.base.exception import ServiceException


class InvalidFileFormat(ServiceException):
    default_message = "Unsupported file format"

    def __init__(self, allowed_extensions: list[str]) -> None:
        self.allowed_extensions = allowed_extensions
        super().__init__(
            f"Unsupported file format. Allowed: {', '.join(allowed_extensions)}"
        )


class FileTooLarge(ServiceException):
    default_message = "File is too large"

    def __init__(self, max_size_bytes: int) -> None:
        self.max_size_bytes = max_size_bytes
        super().__init__(
            f"File is too large. Maximum size: {max_size_bytes} bytes"
        )


class EmptyFile(ServiceException):
    default_message = "File is empty"

    def __init__(self, filename: Optional[str] = None) -> None:
        self.filename = filename
        super().__init__(
            f"File '{filename}' is empty" if filename else "File is empty"
        )


class CorruptedFile(ServiceException):
    default_message = "File is corrupted"
