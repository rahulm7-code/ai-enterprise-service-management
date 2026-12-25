"""Read-only SLA monitoring; SQL filters and aggregates before pagination."""

from datetime import datetime

from sqlalchemy import case, func, select, true
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.errors import ServiceError, core_unavailable
from app.models import Incident
from app.schemas.auth import UserSummary
from app.schemas.incidents import Priority
from app.schemas.sla import SlaIncidentView, SlaPage, SlaSummary
from app.services.incidents import not_found, visible_incidents
from app.services.sla_logic import (
    APPROACHING_WINDOW,
    SLA_STATES,
    SlaState,
    classify_sla,
    deadline_delta,
    met_rate_pct,
)


def sla_state_expression(as_of: datetime):
    """SQL equivalent of classify_sla; real SQL boundary parity is tested separately."""
    return case(
        (Incident.priority_review_required == true(), "PROVISIONAL"),
        (
            Incident.resolved_at.is_not(None),
            case((Incident.resolved_at <= Incident.resolution_due_at, "MET"), else_="MISSED"),
        ),
        (Incident.resolution_due_at < as_of, "BREACHED"),
        (Incident.resolution_due_at <= as_of + APPROACHING_WINDOW, "APPROACHING"),
        else_="ON_TRACK",
    )


def filters(priority: Priority | None, team_id: int | None) -> list:
    predicates = []
    if priority is not None:
        predicates.append(Incident.priority == priority)
    if team_id is not None:
        predicates.append(Incident.assigned_team_id == team_id)
    return predicates


def snapshot(incident: Incident, as_of: datetime) -> SlaIncidentView:
    due, resolved = incident.resolution_due_at, incident.resolved_at
    review = incident.priority_review_required
    return SlaIncidentView(
        incident_id=incident.incident_id,
        incident_reference=f"INC-{incident.incident_id:08d}",
        subject=incident.subject,
        status=incident.status,
        priority=incident.priority,
        category=incident.category,
        assigned_team_id=incident.assigned_team_id,
        priority_review_required=review,
        policy_version_id=incident.policy_version_id,
        resolution_due_at=due,
        resolved_at=resolved,
        as_of=as_of,
        sla_state=classify_sla(review, due, resolved, as_of),
        deadline_delta_seconds=deadline_delta(due, resolved, as_of),
        provisional_overdue=review and as_of > due,
    )


def require_staff(user: UserSummary) -> None:
    if user.role not in ("ANALYST", "MANAGER"):
        raise ServiceError(403, "FORBIDDEN", "Insufficient role for this operation")


class SlaService:
    def __init__(self, session: Session) -> None:
        self.session = session

    def detail(self, user: UserSummary, incident_id: int, as_of: datetime) -> SlaIncidentView:
        try:
            incident = self.session.scalar(
                visible_incidents(user).where(Incident.incident_id == incident_id)
            )
            if incident is None:
                raise not_found()
            return snapshot(incident, as_of)
        except SQLAlchemyError:
            raise core_unavailable() from None

    def list(
        self, user: UserSummary, as_of: datetime, offset: int, limit: int,
        state: SlaState | None, priority: Priority | None, team_id: int | None,
    ) -> SlaPage:
        require_staff(user)
        predicates = filters(priority, team_id)
        if state is not None:
            predicates.append(sla_state_expression(as_of) == state)
        try:
            total = self.session.scalar(
                select(func.count()).select_from(Incident).where(*predicates)
            )
            rows = self.session.scalars(
                select(Incident).where(*predicates)
                .order_by(Incident.resolution_due_at, Incident.incident_id)
                .offset(offset).limit(limit)
            )
            return SlaPage(
                as_of=as_of, items=[snapshot(row, as_of) for row in rows],
                offset=offset, limit=limit, total=total,
            )
        except SQLAlchemyError:
            raise core_unavailable() from None

    def summary(
        self, user: UserSummary, as_of: datetime, priority: Priority | None, team_id: int | None,
    ) -> SlaSummary:
        require_staff(user)
        # Derive the state once in a subquery so SQL Server groups by a named column.
        rows = select(
            sla_state_expression(as_of).label("sla_state"),
            case(
                (
                    (Incident.priority_review_required == true())
                    & (Incident.resolution_due_at < as_of),
                    1,
                ),
                else_=0,
            ).label("provisional_overdue"),
        ).where(*filters(priority, team_id)).subquery()
        counts = dict.fromkeys(SLA_STATES, 0)
        overdue = 0
        try:
            for state, count, n_overdue in self.session.execute(
                select(rows.c.sla_state, func.count(), func.sum(rows.c.provisional_overdue))
                .group_by(rows.c.sla_state)
            ):
                counts[state] = count
                overdue += n_overdue
        except SQLAlchemyError:
            raise core_unavailable() from None
        return SlaSummary(
            as_of=as_of, counts=counts, total=sum(counts.values()),
            provisional_overdue=overdue, official_completed=counts["MET"] + counts["MISSED"],
            resolution_met_rate_pct=met_rate_pct(counts["MET"], counts["MISSED"]),
        )
