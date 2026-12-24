"""Role-gated incident workflow and internal history endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.api.dependencies import require_roles
from app.api.v1.incidents import IncidentId
from app.db.session import get_db_session
from app.schemas.auth import UserSummary
from app.schemas.incidents import IncidentDetail
from app.schemas.lifecycle import (
    AssignmentCommand,
    AuditPage,
    ReopenCommand,
    ResolveCommand,
    StaffResolutionPage,
    TriageCommand,
    TriageResult,
    VersionedCommand,
)
from app.services.lifecycle import LifecycleService

router = APIRouter(prefix="/incidents", tags=["Incident lifecycle"])
Analyst = Annotated[UserSummary, Depends(require_roles("ANALYST"))]
Manager = Annotated[UserSummary, Depends(require_roles("MANAGER"))]
SupportStaff = Annotated[UserSummary, Depends(require_roles("ANALYST", "MANAGER"))]


def get_lifecycle_service(
    session: Annotated[Session, Depends(get_db_session)],
) -> LifecycleService:
    return LifecycleService(session)


LifecycleDep = Annotated[LifecycleService, Depends(get_lifecycle_service)]
Offset = Annotated[int, Query(ge=0, le=2147483647)]
Limit = Annotated[int, Query(ge=1, le=100)]


@router.post("/{incident_id}/triage", response_model=TriageResult)
def triage(
    incident_id: IncidentId, command: TriageCommand, response: Response,
    user: Analyst, service: LifecycleDep,
) -> TriageResult:
    response.headers["Cache-Control"] = "no-store"
    return service.triage(user, incident_id, command)


@router.post("/{incident_id}/assignment", response_model=IncidentDetail)
def assignment(
    incident_id: IncidentId, command: AssignmentCommand, response: Response,
    user: SupportStaff, service: LifecycleDep,
) -> IncidentDetail:
    response.headers["Cache-Control"] = "no-store"
    return service.assign(user, incident_id, command)


@router.post("/{incident_id}/start", response_model=IncidentDetail)
def start(
    incident_id: IncidentId, command: VersionedCommand, response: Response,
    user: Analyst, service: LifecycleDep,
) -> IncidentDetail:
    response.headers["Cache-Control"] = "no-store"
    return service.start(user, incident_id, command)


@router.post("/{incident_id}/resolve", response_model=IncidentDetail)
def resolve(
    incident_id: IncidentId, command: ResolveCommand, response: Response,
    user: Analyst, service: LifecycleDep,
) -> IncidentDetail:
    response.headers["Cache-Control"] = "no-store"
    return service.resolve(user, incident_id, command)


@router.post("/{incident_id}/reopen", response_model=IncidentDetail)
def reopen(
    incident_id: IncidentId, command: ReopenCommand, response: Response,
    user: Analyst, service: LifecycleDep,
) -> IncidentDetail:
    response.headers["Cache-Control"] = "no-store"
    return service.reopen(user, incident_id, command)


@router.post("/{incident_id}/close", response_model=IncidentDetail)
def close(
    incident_id: IncidentId, command: VersionedCommand, response: Response,
    user: Manager, service: LifecycleDep,
) -> IncidentDetail:
    response.headers["Cache-Control"] = "no-store"
    return service.close(user, incident_id, command)


@router.get("/{incident_id}/audit", response_model=AuditPage)
def audit(
    incident_id: IncidentId, response: Response, user: SupportStaff, service: LifecycleDep,
    offset: Offset = 0, limit: Limit = 25,
) -> AuditPage:
    response.headers["Cache-Control"] = "no-store"
    return service.audits(user, incident_id, offset, limit)


@router.get("/{incident_id}/resolutions", response_model=StaffResolutionPage)
def resolutions(
    incident_id: IncidentId, response: Response, user: SupportStaff, service: LifecycleDep,
    offset: Offset = 0, limit: Limit = 25,
) -> StaffResolutionPage:
    response.headers["Cache-Control"] = "no-store"
    return service.resolutions(user, incident_id, offset, limit)
