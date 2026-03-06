
class ServiceException(Exception):
    pass


class NoRightsService(ServiceException):
    pass


class ResourceNotFound(ServiceException):
    pass


class IDAlreadyExists(ServiceException):
    pass


class InvalidJWTToken(ServiceException):
    pass


class UserNotFoundServ(ServiceException):
    pass


class InsertionErrorService(ServiceException):
    pass


class TooManyRunningProcesses(ServiceException):
    pass


class ProcessingBlocked(ServiceException):
    pass


class CorruptedFile(ServiceException):
    pass


class TooManyCharacters(ServiceException):
    def __init__(self, max_chars: int):
        self.detail = f"Too many characters. Maximum length: {max_chars}"


class EmptyFileException(ServiceException):
    pass


class InvalidFileFormat(ServiceException):
    def __init__(self, allowed_extensions):
        self.detail=f'Unsupported file format. Allowed: {', '.join(allowed_extensions)}'