"""One error format for every API error: {"error": code, "message": text, "fields"?: {...}}."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.shared.errors import DomainError


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(DomainError)
    async def domain_error(_request: Request, exc: DomainError) -> JSONResponse:
        content: dict[str, object] = {"error": exc.code, "message": exc.message}
        if exc.fields:
            content["fields"] = exc.fields
        return JSONResponse(status_code=exc.status_code, content=content)

    @app.exception_handler(RequestValidationError)
    async def validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
        fields: dict[str, str] = {}
        for error in exc.errors():
            location = [str(part) for part in error["loc"] if part not in ("body", "query")]
            key = ".".join(location) or "_"
            fields.setdefault(key, str(error["msg"]).removeprefix("Value error, "))
        message = next(iter(fields.values()), "Invalid request.")
        return JSONResponse(
            status_code=422,
            content={"error": "validation_error", "message": message, "fields": fields},
        )

    @app.exception_handler(HTTPException)
    async def http_error(_request: Request, exc: HTTPException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code, content={"error": "http_error", "message": exc.detail}
        )
