"""Explicit versioned business commands and protected operational views."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.incidents import (
    Category,
    IncidentDetail,
    PositiveId,
    ResolutionView,
    VerifiedLevel,
    as_utc,
    validate_text,
)

AssignmentReason = Literal[
    "SPECIALIST_REQUIRED",
    "TEAM_CAPACITY",
    "CORRECT_MISROUTING",
    "POLICY_TEAM_UNAVAILABLE",
    "SERVICE_OWNERSHIP",
]
ReopenReason = Literal[
    "ISSUE_RECURRED", "RESOLUTION_INCOMPLETE", "VALIDATION_FAILED", "NEW_EVIDENCE"
]


class VersionedCommand(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    expected_version: int = Field(gt=0, le=2147483647)


class TriageCommand(VersionedCommand):
    category: Category
    verified_impact: VerifiedLevel
    verified_urgency: VerifiedLevel


class AssignmentCommand(VersionedCommand):
    team_id: PositiveId
    reason: AssignmentReason | None = None


class ResolveCommand(VersionedCommand):
    summary: str = Field(min_length=1, max_length=4000)
    root_cause_status: Literal["CONFIRMED", "UNCONFIRMED"]
    root_cause: str | None = Field(default=None, min_length=1, max_length=4000)
    evidence: str | None = Field(default=None, min_length=1, max_length=8000)

    @field_validator("summary", "root_cause")
    @classmethod
    def short_text(cls, value: str | None) -> str | None:
        return None if value is None else validate_text(value, 4000)

    @field_validator("evidence")
    @classmethod
    def evidence_text(cls, value: str | None) -> str | None:
        return None if value is None else validate_text(value, 8000)

    @model_validator(mode="after")
    def require_confirmed_evidence(self):
        if self.root_cause_status == "CONFIRMED" and not (self.root_cause and self.evidence):
            raise ValueError("Confirmed root cause requires cause and evidence")
        return self


class ReopenCommand(VersionedCommand):
    reason: ReopenReason


class TriageResult(IncidentDetail):
    suggested_team_id: int
    suggested_team_active: bool


class StaffResolutionView(ResolutionView):
    resolved_by: int
    root_cause: str | None
    evidence: str | None


class StaffResolutionPage(BaseModel):
    items: list[StaffResolutionView]
    offset: int
    limit: int
    total: int


class AuditView(BaseModel):
    audit_event_id: int
    occurred_at: datetime
    actor_type: str
    actor_user_id: int | None
    incident_id: int | None
    entity_type: str
    entity_id: int
    action: str
    correlation_id: UUID
    details: dict[str, str | int | bool | None]

    @field_validator("occurred_at")
    @classmethod
    def timestamp(cls, value: datetime) -> datetime:
        return as_utc(value)


class AuditPage(BaseModel):
    items: list[AuditView]
    offset: int
    limit: int
    total: int
