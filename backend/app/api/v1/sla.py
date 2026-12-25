"""Owner-scoped SLA detail and support-only operational monitoring."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.api.dependencies import CurrentUser, require_roles
from app.api.v1.incidents import IncidentId
from app.db.session import get_db_session
from app.schemas.auth import UserSummary
from app.schemas.incidents import Priority
from app.schemas.sla import SlaIncidentView, SlaPage, SlaSummary
from app.services.incidents import utc_now
from app.services.sla import SlaService
from app.services.sla_logic import SlaState

router = APIRouter(prefix="/sla", tags=["SLA Monitoring"])
Staff = Annotated[UserSummary, Depends(require_roles("ANALYST", "MANAGER"))]
TeamId = Annotated[int | None, Query(gt=0, le=9223372036854775807)]


def get_sla_as_of() -> datetime:
    """Sample the server's UTC clock exactly once per request."""
    return utc_now()


def get_sla_service(session: Annotated[Session, Depends(get_db_session)]) -> SlaService:
    return SlaService(session)


SlaClock = Annotated[datetime, Depends(get_sla_as_of)]
SlaServiceDep = Annotated[SlaService, Depends(get_sla_service)]


@router.get("/incidents", response_model=SlaPage)
def list_sla(
    response: Response, user: Staff, service: SlaServiceDep, as_of: SlaClock,
    offset: Annotated[int, Query(ge=0, le=2147483647)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    sla_state: SlaState | None = None,
    priority: Priority | None = None,
    team_id: TeamId = None,
) -> SlaPage:
    response.headers["Cache-Control"] = "no-store"
    return service.list(user, as_of, offset, limit, sla_state, priority, team_id)


@router.get("/summary", response_model=SlaSummary)
def sla_summary(
    response: Response, user: Staff, service: SlaServiceDep, as_of: SlaClock,
    priority: Priority | None = None,
    team_id: TeamId = None,
) -> SlaSummary:
    response.headers["Cache-Control"] = "no-store"
    return service.summary(user, as_of, priority, team_id)


@router.get("/incidents/{incident_id}", response_model=SlaIncidentView)
def incident_sla(
    incident_id: IncidentId, response: Response, user: CurrentUser,
    service: SlaServiceDep, as_of: SlaClock,
) -> SlaIncidentView:
    response.headers["Cache-Control"] = "no-store"
    return service.detail(user, incident_id, as_of)
