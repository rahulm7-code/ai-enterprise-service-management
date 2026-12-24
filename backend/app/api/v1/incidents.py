"""Authenticated incident intake, queue, detail and clarification endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Response
from sqlalchemy.orm import Session

from app.api.dependencies import CurrentUser, require_roles
from app.db.session import get_db_session
from app.schemas.auth import UserSummary
from app.schemas.incidents import (
    Category,
    CommentCreate,
    CommentResult,
    IncidentCreate,
    IncidentDetail,
    IncidentPage,
    IncidentStatus,
)
from app.services.incidents import IncidentService

router = APIRouter(prefix="/incidents", tags=["Incidents"])
Employee = Annotated[UserSummary, Depends(require_roles("EMPLOYEE"))]
IncidentId = Annotated[int, Path(gt=0, le=9223372036854775807)]


def get_incident_service(
    session: Annotated[Session, Depends(get_db_session)],
) -> IncidentService:
    return IncidentService(session)


IncidentServiceDep = Annotated[IncidentService, Depends(get_incident_service)]


@router.post("", response_model=IncidentDetail, status_code=201)
def create_incident(
    command: IncidentCreate, response: Response, user: Employee, service: IncidentServiceDep
) -> IncidentDetail:
    response.headers["Cache-Control"] = "no-store"
    result = service.create(user, command)
    response.headers["Location"] = f"/api/v1/incidents/{result.incident_id}"
    return result


@router.get("", response_model=IncidentPage)
def list_incidents(
    response: Response,
    user: CurrentUser,
    service: IncidentServiceDep,
    offset: Annotated[int, Query(ge=0, le=2147483647)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    status: IncidentStatus | None = None,
    category: Category | None = None,
    team_id: Annotated[int | None, Query(gt=0, le=9223372036854775807)] = None,
) -> IncidentPage:
    response.headers["Cache-Control"] = "no-store"
    return service.list(user, offset, limit, status, category, team_id)


@router.get("/{incident_id}", response_model=IncidentDetail)
def get_incident(
    incident_id: IncidentId, response: Response, user: CurrentUser, service: IncidentServiceDep
) -> IncidentDetail:
    response.headers["Cache-Control"] = "no-store"
    return service.get(user, incident_id)


@router.post("/{incident_id}/comments", response_model=CommentResult, status_code=201)
def add_comment(
    incident_id: IncidentId, command: CommentCreate, response: Response,
    user: CurrentUser, service: IncidentServiceDep,
) -> CommentResult:
    response.headers["Cache-Control"] = "no-store"
    return service.add_comment(user, incident_id, command)
