"""Initial FastAPI application and process liveness endpoint."""

from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.api.v1.auth import router as auth_router
from app.api.v1.incidents import router as incidents_router
from app.api.v1.lifecycle import router as lifecycle_router
from app.api.v1.sla import router as sla_router
from app.api.v1.support_teams import router as support_teams_router
from app.core.errors import ServiceError, error_response

APP_VERSION = "0.1.0"

app = FastAPI(
    title="ServiceFlow AI",
    version=APP_VERSION,
    description="Enterprise IT service management and governed AI automation.",
)


class HealthResponse(BaseModel):
    """Public contract for the basic liveness endpoint."""

    status: Literal["ok"]
    service: str
    version: str


@app.get("/health", response_model=HealthResponse, tags=["Health"])
def health() -> HealthResponse:
    """Report API liveness without calling databases or AI services."""
    return HealthResponse(
        status="ok",
        service="serviceflow-api",
        version=APP_VERSION,
    )


@app.exception_handler(ServiceError)
async def application_error(request: Request, exc: ServiceError) -> JSONResponse:
    return error_response(exc)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    # Never return raw invalid input or context; a login error may contain a password.
    return JSONResponse(
        status_code=422,
        content={
            "detail": [
                {"loc": list(error["loc"]), "type": error["type"], "msg": "Invalid request field"}
                for error in exc.errors()
            ]
        },
        headers={"Cache-Control": "no-store"},
    )


app.include_router(auth_router, prefix="/api/v1")
app.include_router(incidents_router, prefix="/api/v1")
app.include_router(lifecycle_router, prefix="/api/v1")
app.include_router(support_teams_router, prefix="/api/v1")
app.include_router(sla_router, prefix="/api/v1")
