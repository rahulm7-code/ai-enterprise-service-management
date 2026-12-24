"""Strict incident commands and explicit employee-safe response contracts."""

from datetime import UTC, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

IncidentStatus = Literal["NEW", "ASSIGNED", "IN_PROGRESS", "RESOLVED", "CLOSED"]
Category = Literal["IDENTITY_ACCESS", "NETWORK", "APPLICATION", "OTHER"]
ReportedLevel = Literal["HIGH", "MEDIUM", "LOW", "UNKNOWN"]
VerifiedLevel = Literal["HIGH", "MEDIUM", "LOW"]
Priority = Literal["P1", "P2", "P3", "P4"]
CommentKind = Literal["COMMENT", "REOPEN_REQUEST"]
PositiveId = Annotated[int, Field(gt=0, le=9223372036854775807)]


def validate_text(value: str, max_units: int) -> str:
    value = value.strip()
    if not value or "\x00" in value:
        raise ValueError("Nonblank text without NUL characters is required")
    try:
        units = len(value.encode("utf-16-le")) // 2
    except UnicodeEncodeError:
        raise ValueError("Invalid Unicode text") from None
    if units > max_units:
        raise ValueError("Text exceeds the permitted length")
    return value


def as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    # The SQL DATETIME2 columns store UTC without an offset.
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


class IncidentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    subject: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1, max_length=8000)
    reported_impact: ReportedLevel
    reported_urgency: ReportedLevel
    related_incident_id: PositiveId | None = None

    @field_validator("subject")
    @classmethod
    def subject_text(cls, value: str) -> str:
        return validate_text(value, 200)

    @field_validator("description")
    @classmethod
    def description_text(cls, value: str) -> str:
        return validate_text(value, 8000)


class CommentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    body: str = Field(min_length=1, max_length=4000)
    comment_kind: CommentKind = "COMMENT"
    expected_version: int = Field(gt=0, le=2147483647)

    @field_validator("body")
    @classmethod
    def body_text(cls, value: str) -> str:
        return validate_text(value, 4000)


class IncidentSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    incident_id: int
    incident_reference: str
    requester_id: int
    subject: str
    status: IncidentStatus
    category: Category | None
    assigned_team_id: int | None
    reported_impact: ReportedLevel
    reported_urgency: ReportedLevel
    verified_impact: VerifiedLevel | None
    verified_urgency: VerifiedLevel | None
    priority: Priority
    priority_review_required: bool
    policy_version_id: int
    resolution_due_at: datetime
    resolved_at: datetime | None
    closed_at: datetime | None
    related_incident_id: int | None
    version_no: int
    created_at: datetime
    updated_at: datetime

    @field_validator("resolution_due_at", "resolved_at", "closed_at", "created_at", "updated_at")
    @classmethod
    def timestamps(cls, value: datetime | None) -> datetime | None:
        return as_utc(value)


class CommentView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    comment_id: int
    author_id: int
    comment_kind: CommentKind
    body: str
    created_at: datetime

    @field_validator("created_at")
    @classmethod
    def timestamp(cls, value: datetime) -> datetime:
        return as_utc(value)


class ResolutionView(BaseModel):
    """Shared resolution summary; internal cause/evidence are not returned here."""

    model_config = ConfigDict(from_attributes=True)
    resolution_id: int
    summary: str
    root_cause_status: Literal["CONFIRMED", "UNCONFIRMED"]
    resolved_at: datetime

    @field_validator("resolved_at")
    @classmethod
    def timestamp(cls, value: datetime) -> datetime:
        return as_utc(value)


class IncidentDetail(IncidentSummary):
    description: str
    comments: list[CommentView]
    resolutions: list[ResolutionView]


class IncidentPage(BaseModel):
    items: list[IncidentSummary]
    offset: int
    limit: int
    total: int


class CommentResult(BaseModel):
    incident_id: int
    version_no: int
    comment: CommentView
