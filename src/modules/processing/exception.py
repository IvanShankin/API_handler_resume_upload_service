from src.modules.base.exception import NotFoundData, ServiceException


class ProcessingNotFound(NotFoundData):
    default_message = "Processing not found"


class ProcessingBlocked(ServiceException):
    default_message = (
        "Processing is temporarily blocked for this user. Please try again later."
    )


class ProcessingLimitExceeded(ServiceException):
    default_message = "Maximum number of active processing requests reached"
