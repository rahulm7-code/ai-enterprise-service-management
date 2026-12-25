"""Read-only operational SLA API contracts."""

from datetime import datetime

from pydantic import BaseModel, field_validator

from app.schemas.incidents import Category, IncidentStatus, Priority, as_utc
from app.services.sla_logic import SlaState


class SlaIncidentView(BaseModel):
    incident_id: int
    incident_reference: str
    subject: str
    status: IncidentStatus
    priority: Priority
    category: Category | None
    assigned_team_id: int | None
    priority_review_required: bool
    policy_version_id: int
    resolution_due_at: datetime
    resolved_at: datetime | None
    as_of: datetime
    sla_state: SlaState
    deadline_delta_seconds: float
    provisional_overdue: bool

    @field_validator("resolution_due_at", "resolved_at", "as_of")
    @classmethod
    def timestamps(cls, value: datetime | None) -> datetime | None:
        return as_utc(value)


class SlaPage(BaseModel):
    as_of: datetime
    items: list[SlaIncidentView]
    offset: int
    limit: int
    total: int

    @field_validator("as_of")
    @classmethod
    def timestamp(cls, value: datetime) -> datetime:
        return as_utc(value)


class SlaSummary(BaseModel):
    as_of: datetime
    counts: dict[SlaState, int]
    total: int
    provisional_overdue: int
    official_completed: int
    resolution_met_rate_pct: float | None

    @field_validator("as_of")
    @classmethod
    def timestamp(cls, value: datetime) -> datetime:
        return as_utc(value)
