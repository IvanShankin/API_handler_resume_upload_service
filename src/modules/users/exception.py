from src.modules.base.exception import NotFoundData, ServiceException


class UserNotFound(NotFoundData):
    default_message = "User not found"


class UserAlreadyExists(ServiceException):
    default_message = "User already exists"
