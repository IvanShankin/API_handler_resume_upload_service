from src.modules.base.exception import ServiceException


class InvalidCredentials(ServiceException):
    default_message = "Invalid credentials"


class InvalidJWTToken(ServiceException):
    default_message = "Invalid or expired JWT token"
