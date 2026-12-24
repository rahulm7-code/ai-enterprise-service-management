"""Redacted, consistent application errors."""

from uuid import uuid4

from fastapi.responses import JSONResponse


class ServiceError(Exception):
    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


def error_response(error: ServiceError) -> JSONResponse:
    headers = {"Cache-Control": "no-store"}
    if error.status_code == 401:
        headers["WWW-Authenticate"] = "Bearer"
    return JSONResponse(
        status_code=error.status_code,
        content={
            "code": error.code,
            "message": error.message,
            "correlation_id": str(uuid4()),
        },
        headers=headers,
    )


def unauthorized(code: str = "AUTH_REQUIRED") -> ServiceError:
    return ServiceError(401, code, "Authentication failed")


def core_unavailable() -> ServiceError:
    return ServiceError(503, "CORE_UNAVAILABLE", "Service temporarily unavailable")
