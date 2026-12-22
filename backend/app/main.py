"""Initial FastAPI application and process liveness endpoint."""

from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel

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
