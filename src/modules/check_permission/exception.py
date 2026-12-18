from src.modules.base.exception import ServiceException


class PermissionDenied(ServiceException):
    default_message = "You do not have access to this resource"
