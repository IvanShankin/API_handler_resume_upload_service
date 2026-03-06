from fastapi import FastAPI
from starlette.responses import JSONResponse

from src.exeptions.service_exc import ResourceNotFound, NoRightsService, ServiceException, ProcessingBlocked, \
    TooManyRunningProcesses, InsertionErrorService, InvalidFileFormat, EmptyFileException, TooManyCharacters, \
    CorruptedFile


def register_exception_handlers(app: FastAPI):

    @app.exception_handler(ServiceException)
    async def service_handler(request, exc):
        return JSONResponse(status_code=500, content={"detail": "Server Error"})

    @app.exception_handler(ResourceNotFound)
    async def not_found_handler(request, exc):
        return JSONResponse(status_code=404, content={"detail": "Not found"})

    @app.exception_handler(NoRightsService)
    async def no_rights_handler(request, exc):
        return JSONResponse(status_code=403, content={"detail": "Forbidden"})

    @app.exception_handler(ProcessingBlocked)
    async def to_many_requests(request, exc):
        return JSONResponse(status_code=429, content={"detail": "Too Many Requests"})

    @app.exception_handler(TooManyRunningProcesses)
    async def to_many_requests(request, exc):
        return JSONResponse(status_code=429, content={"detail": "Too Many Requests"})

    @app.exception_handler(InsertionErrorService)
    async def id_already_exists(request, exc):
        return JSONResponse(status_code=409, content={"detail": "ID already exists"})

    @app.exception_handler(InvalidFileFormat)
    async def unsupported_media_type(request, exc: InvalidFileFormat):
        return JSONResponse(status_code=415, content={"detail": exc.detail})

    @app.exception_handler(TooManyCharacters)
    async def payload_too_large(request, exc: TooManyCharacters):
        return JSONResponse(status_code=413, content={"detail": exc.detail})

    @app.exception_handler(EmptyFileException)
    async def empty_file(request, exc):
        return JSONResponse(status_code=400, content={"detail": "bad request"})

    @app.exception_handler(CorruptedFile)
    async def corrupted_file(request, exc):
        return JSONResponse(status_code=400, content={"detail": "corrupted file"})