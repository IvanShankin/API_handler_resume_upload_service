class ServiceException(Exception):
    default_message = "Service exception"

    def __init__(self, message: str | None = None) -> None:
        self.message = message or self.default_message
        super().__init__(self.message)

    def __str__(self) -> str:
        return self.message


class RepositoryException(Exception):
    default_message = "Repository exception"

    def __init__(self, message: str | None = None) -> None:
        self.message = message or self.default_message
        super().__init__(self.message)

    def __str__(self) -> str:
        return self.message


class InfrastructureException(Exception):
    default_message = "Infrastructure exception"

    def __init__(self, message: str | None = None) -> None:
        self.message = message or self.default_message
        super().__init__(self.message)

    def __str__(self) -> str:
        return self.message


class NotFoundData(ServiceException):
    default_message = "Not found data"


class DataAlreadyExists(ServiceException):
    default_message = "Data already exists"


class HasDependencies(ServiceException):
    default_message = "Has dependencies"


class DeleteError(ServiceException):
    default_message = "Delete error"


class ValidationError(ServiceException):
    default_message = "Validation error"


class NoDataForUpdate(ServiceException):
    default_message = "No data for update"


class ContentTooLong(ServiceException):
    default_message = "Too many characters"

    def __init__(self, max_chars: int) -> None:
        self.max_chars = max_chars
        super().__init__(f"Too many characters. Maximum length: {max_chars}")
