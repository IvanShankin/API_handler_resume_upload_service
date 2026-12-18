import logging
from typing import Any

from fastapi import FastAPI
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from slowapi.errors import RateLimitExceeded
from sqlalchemy.exc import IntegrityError
from starlette.responses import JSONResponse

from src.modules.auth.exception import InvalidCredentials, InvalidJWTToken
from src.modules.base.exception import (
    ContentTooLong,
    DataAlreadyExists,
    DeleteError,
    NotFoundData,
    ServiceException,
    ValidationError,
)
from src.modules.check_permission.exception import PermissionDenied
from src.modules.documents.exception import (
    CorruptedFile,
    EmptyFile,
    FileTooLarge,
    InvalidFileFormat,
)
from src.modules.processing.exception import (
    ProcessingBlocked,
    ProcessingLimitExceeded,
)
from src.modules.users.exception import UserNotFound

logger = logging.getLogger(__name__)


def _mask_sensitive_value(value: Any) -> Any:
    if isinstance(value, dict):
        clean = {}
        for key, item in value.items():
            key_lower = str(key).lower()
            if any(
                marker in key_lower
                for marker in ("password", "secret", "token", "cred", "authorization")
            ):
                clean[key] = "[FILTERED]"
            else:
                clean[key] = _mask_sensitive_value(item)
        return clean
    if isinstance(value, list):
        return [_mask_sensitive_value(item) for item in value]
    return value


def _sanitize_validation_error(error: dict) -> dict:
    sanitized = {}
    for key, value in error.items():
        if key == "ctx":
            if isinstance(value, dict):
                sanitized[key] = {
                    ctx_key: str(ctx_value)
                    if isinstance(ctx_value, Exception)
                    else ctx_value
                    for ctx_key, ctx_value in value.items()
                }
            else:
                sanitized[key] = str(value)
        elif key == "input":
            loc_parts = [str(part).lower() for part in error.get("loc", ())]
            if any(
                marker in part
                for part in loc_parts
                for marker in ("password", "secret", "token", "cred")
            ):
                sanitized[key] = "[FILTERED]"
            elif isinstance(value, (dict, list)):
                sanitized[key] = _mask_sensitive_value(value)
            else:
                sanitized[key] = value
        else:
            sanitized[key] = value
    return sanitized


def register_exception_handlers(app: FastAPI) -> None:
    # ==================== 400 Bad Request ====================
    @app.exception_handler(ValidationError)
    async def validation_error_handler(request, exc):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(DeleteError)
    async def delete_error_handler(request, exc):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(EmptyFile)
    async def empty_file_handler(request, exc):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(CorruptedFile)
    async def corrupted_file_handler(request, exc):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    # ==================== 401 Unauthorized ====================
    @app.exception_handler(InvalidCredentials)
    async def invalid_credentials_handler(request, exc):
        return JSONResponse(status_code=401, content={"detail": str(exc)})

    @app.exception_handler(InvalidJWTToken)
    async def invalid_jwt_token_handler(request, exc):
        return JSONResponse(status_code=401, content={"detail": "Invalid or expired token"})

    # ==================== 403 Forbidden ====================
    @app.exception_handler(PermissionDenied)
    async def permission_error_handler(request, exc):
        return JSONResponse(status_code=403, content={"detail": str(exc)})

    # ==================== 404 Not Found ====================
    @app.exception_handler(NotFoundData)
    async def not_found_data_handler(request, exc):
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(UserNotFound)
    async def user_not_found_handler(request, exc):
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    # ==================== 409 Conflict ====================
    @app.exception_handler(DataAlreadyExists)
    async def data_already_exists_handler(request, exc):
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @app.exception_handler(IntegrityError)
    async def integrity_error_handler(request, exc):
        return JSONResponse(
            status_code=409,
            content={"detail": "Conflict with current state of resource."},
        )

    # ==================== 413 Payload Too Large ====================
    @app.exception_handler(ContentTooLong)
    async def content_too_long_handler(request, exc):
        return JSONResponse(status_code=413, content={"detail": str(exc)})

    @app.exception_handler(FileTooLarge)
    async def file_too_large_handler(request, exc):
        return JSONResponse(status_code=413, content={"detail": str(exc)})

    # ==================== 415 Unsupported Media Type ====================
    @app.exception_handler(InvalidFileFormat)
    async def invalid_file_format_handler(request, exc):
        return JSONResponse(status_code=415, content={"detail": str(exc)})

    # ==================== 422 Unprocessable Entity ====================
    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request, exc: RequestValidationError):
        errors = exc.errors()
        readable_msg = "Validation error"
        if errors:
            first_error = errors[0]
            location = first_error.get("loc")
            field = location[-1] if location else "body"
            readable_msg = f"{field}: {first_error.get('msg', 'Validation error')}"

        sanitized_errors = [
            _sanitize_validation_error(error) for error in errors
        ]
        return JSONResponse(
            status_code=422,
            content={
                "detail": readable_msg,
                "message": readable_msg,
                "errors": jsonable_encoder(sanitized_errors),
            },
        )

    # ==================== 429 Too Many Requests ====================
    @app.exception_handler(ProcessingBlocked)
    async def processing_blocked_handler(request, exc):
        return JSONResponse(status_code=429, content={"detail": str(exc)})

    @app.exception_handler(ProcessingLimitExceeded)
    async def processing_limit_handler(request, exc):
        return JSONResponse(status_code=429, content={"detail": str(exc)})

    @app.exception_handler(RateLimitExceeded)
    async def rate_limit_handler(request, exc: RateLimitExceeded):
        return JSONResponse(
            status_code=429,
            content={
                "detail": f"Rate limit exceeded: {exc.detail}. Please try again later."
            },
            headers={"Retry-After": str(getattr(exc, "retry_after", 60))},
        )

    # ==================== 500 Internal Server Error ====================
    @app.exception_handler(ServiceException)
    async def service_handler(request, exc):
        logger.error(f"ServiceException: {exc}", exc_info=True)
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal service error."},
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request, exc):
        logger.error(f"Unhandled server exception: {exc}", exc_info=True)
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error."},
        )
