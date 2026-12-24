"""Incident lifecycle persistence and audit history; workflows live in services."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Identity,
    Index,
    Integer,
    String,
    Unicode,
    text,
)
from sqlalchemy.dialects.mssql import DATETIME2, NVARCHAR, UNIQUEIDENTIFIER
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Incident(Base):
    __tablename__ = "incidents"
    __table_args__ = (
        CheckConstraint(
            "LEN(LTRIM(RTRIM(subject))) > 0",
            name="ck_incidents_subject",
        ),
        CheckConstraint(
            "LEN(LTRIM(RTRIM(description))) > 0",
            name="ck_incidents_description",
        ),
        CheckConstraint(
            "status IN ('NEW', 'ASSIGNED', 'IN_PROGRESS', 'RESOLVED', 'CLOSED')",
            name="ck_incidents_status",
        ),
        CheckConstraint(
            "category IS NULL OR category IN ('IDENTITY_ACCESS', 'NETWORK', "
            "'APPLICATION', 'OTHER')",
            name="ck_incidents_category",
        ),
        CheckConstraint(
            "reported_impact IN ('HIGH', 'MEDIUM', 'LOW', 'UNKNOWN')",
            name="ck_incidents_reported_impact",
        ),
        CheckConstraint(
            "reported_urgency IN ('HIGH', 'MEDIUM', 'LOW', 'UNKNOWN')",
            name="ck_incidents_reported_urgency",
        ),
        CheckConstraint(
            "verified_impact IS NULL OR verified_impact IN ('HIGH', 'MEDIUM', "
            "'LOW')",
            name="ck_incidents_verified_impact",
        ),
        CheckConstraint(
            "verified_urgency IS NULL OR verified_urgency IN ('HIGH', 'MEDIUM', "
            "'LOW')",
            name="ck_incidents_verified_urgency",
        ),
        CheckConstraint(
            "priority IN ('P1', 'P2', 'P3', 'P4')",
            name="ck_incidents_priority",
        ),
        CheckConstraint(
            "(priority_review_required = 1 AND verified_impact IS NULL AND "
            "verified_urgency IS NULL AND priority = 'P3') OR "
            "(priority_review_required = 0 AND verified_impact IS NOT NULL AND "
            "verified_urgency IS NOT NULL)",
            name="ck_incidents_priority_review",
        ),
        CheckConstraint(
            "(status = 'NEW' AND assigned_team_id IS NULL) OR (status <> 'NEW' "
            "AND assigned_team_id IS NOT NULL AND category IS NOT NULL AND "
            "priority_review_required = 0)",
            name="ck_incidents_assignment",
        ),
        CheckConstraint(
            "(status IN ('NEW', 'ASSIGNED', 'IN_PROGRESS') AND resolved_at IS "
            "NULL AND closed_at IS NULL) OR (status = 'RESOLVED' AND "
            "resolved_at IS NOT NULL AND closed_at IS NULL) OR (status = "
            "'CLOSED' AND resolved_at IS NOT NULL AND closed_at IS NOT NULL)",
            name="ck_incidents_resolution_state",
        ),
        CheckConstraint(
            "resolution_due_at >= created_at AND updated_at >= created_at AND "
            "(resolved_at IS NULL OR resolved_at >= created_at) AND (closed_at "
            "IS NULL OR closed_at >= resolved_at)",
            name="ck_incidents_timestamps",
        ),
        CheckConstraint(
            "related_incident_id IS NULL OR related_incident_id <> incident_id",
            name="ck_incidents_related_incident",
        ),
        CheckConstraint(
            "version_no > 0",
            name="ck_incidents_version_no",
        ),
        Index("ix_incidents_requester_created", "requester_id", "created_at"),
        Index("ix_incidents_queue", "status", "priority", "created_at"),
        Index("ix_incidents_team_status", "assigned_team_id", "status"),
        Index("ix_incidents_due_status", "resolution_due_at", "status"),
    )

    incident_id: Mapped[int] = mapped_column(
        BigInteger,
        Identity(start=1, increment=1),
        primary_key=True,
        nullable=False,
    )
    requester_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.user_id", name="fk_incidents_requester"),
        nullable=False,
    )
    subject: Mapped[str] = mapped_column(Unicode(200), nullable=False)
    description: Mapped[str] = mapped_column(NVARCHAR(None), nullable=False)
    status: Mapped[str] = mapped_column(String(15), server_default=text("'NEW'"), nullable=False)
    category: Mapped[str | None] = mapped_column(String(30), nullable=True)
    assigned_team_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("support_teams.team_id", name="fk_incidents_assigned_team"),
        nullable=True,
    )
    reported_impact: Mapped[str] = mapped_column(String(10), nullable=False)
    reported_urgency: Mapped[str] = mapped_column(String(10), nullable=False)
    verified_impact: Mapped[str | None] = mapped_column(String(10), nullable=True)
    verified_urgency: Mapped[str | None] = mapped_column(String(10), nullable=True)
    priority: Mapped[str] = mapped_column(String(2), server_default=text("'P3'"), nullable=False)
    priority_review_required: Mapped[bool] = mapped_column(
        Boolean,
        server_default=text("1"),
        nullable=False,
    )
    policy_version_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("policy_versions.policy_version_id", name="fk_incidents_policy_version"),
        nullable=False,
    )
    resolution_due_at: Mapped[datetime] = mapped_column(DATETIME2(precision=3), nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DATETIME2(precision=3), nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(DATETIME2(precision=3), nullable=True)
    related_incident_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("incidents.incident_id", name="fk_incidents_related_incident"),
        nullable=True,
    )
    version_no: Mapped[int] = mapped_column(Integer, server_default=text("1"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DATETIME2(precision=3),
        server_default=text("SYSUTCDATETIME()"),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DATETIME2(precision=3),
        server_default=text("SYSUTCDATETIME()"),
        nullable=False,
    )


class IncidentComment(Base):
    __tablename__ = "incident_comments"
    __table_args__ = (
        CheckConstraint(
            "comment_kind IN ('COMMENT', 'REOPEN_REQUEST')",
            name="ck_incident_comments_kind",
        ),
        CheckConstraint(
            "LEN(LTRIM(RTRIM(body))) > 0",
            name="ck_incident_comments_body",
        ),
        Index("ix_incident_comments_incident_created", "incident_id", "created_at"),
    )

    comment_id: Mapped[int] = mapped_column(
        BigInteger,
        Identity(start=1, increment=1),
        primary_key=True,
        nullable=False,
    )
    incident_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("incidents.incident_id", name="fk_incident_comments_incident"),
        nullable=False,
    )
    author_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.user_id", name="fk_incident_comments_author"),
        nullable=False,
    )
    comment_kind: Mapped[str] = mapped_column(String(20), nullable=False)
    body: Mapped[str] = mapped_column(NVARCHAR(None), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DATETIME2(precision=3),
        server_default=text("SYSUTCDATETIME()"),
        nullable=False,
    )


class IncidentResolution(Base):
    __tablename__ = "incident_resolutions"
    __table_args__ = (
        CheckConstraint(
            "LEN(LTRIM(RTRIM(summary))) > 0",
            name="ck_incident_resolutions_summary",
        ),
        CheckConstraint(
            "root_cause_status IN ('CONFIRMED', 'UNCONFIRMED')",
            name="ck_incident_resolutions_root_cause_status",
        ),
        CheckConstraint(
            "root_cause_status = 'UNCONFIRMED' OR (root_cause IS NOT NULL AND "
            "LEN(LTRIM(RTRIM(root_cause))) > 0 AND evidence IS NOT NULL AND "
            "LEN(LTRIM(RTRIM(evidence))) > 0)",
            name="ck_incident_resolutions_confirmed_evidence",
        ),
        Index("ix_incident_resolutions_incident_resolved", "incident_id", "resolved_at"),
    )

    resolution_id: Mapped[int] = mapped_column(
        BigInteger,
        Identity(start=1, increment=1),
        primary_key=True,
        nullable=False,
    )
    incident_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("incidents.incident_id", name="fk_incident_resolutions_incident"),
        nullable=False,
    )
    resolved_by: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("users.user_id", name="fk_incident_resolutions_resolver"),
        nullable=False,
    )
    summary: Mapped[str] = mapped_column(NVARCHAR(None), nullable=False)
    root_cause_status: Mapped[str] = mapped_column(String(15), nullable=False)
    root_cause: Mapped[str | None] = mapped_column(NVARCHAR(None), nullable=True)
    evidence: Mapped[str | None] = mapped_column(NVARCHAR(None), nullable=True)
    resolved_at: Mapped[datetime] = mapped_column(
        DATETIME2(precision=3),
        server_default=text("SYSUTCDATETIME()"),
        nullable=False,
    )


class AuditEvent(Base):
    __tablename__ = "audit_events"
    __table_args__ = (
        CheckConstraint(
            "(actor_type = 'USER' AND actor_user_id IS NOT NULL) OR (actor_type "
            "= 'SYSTEM' AND actor_user_id IS NULL)",
            name="ck_audit_events_actor",
        ),
        CheckConstraint(
            "LEN(LTRIM(RTRIM(entity_type))) > 0",
            name="ck_audit_events_entity_type",
        ),
        CheckConstraint(
            "entity_id > 0",
            name="ck_audit_events_entity_id",
        ),
        CheckConstraint(
            "LEN(LTRIM(RTRIM(action))) > 0",
            name="ck_audit_events_action",
        ),
        CheckConstraint(
            "details_json IS NULL OR ISJSON(details_json) = 1",
            name="ck_audit_events_details_json",
        ),
        Index("ix_audit_events_incident_occurred", "incident_id", "occurred_at"),
        Index("ix_audit_events_entity_occurred", "entity_type", "entity_id", "occurred_at"),
        Index("ix_audit_events_correlation", "correlation_id"),
    )

    audit_event_id: Mapped[int] = mapped_column(
        BigInteger,
        Identity(start=1, increment=1),
        primary_key=True,
        nullable=False,
    )
    occurred_at: Mapped[datetime] = mapped_column(
        DATETIME2(precision=3),
        server_default=text("SYSUTCDATETIME()"),
        nullable=False,
    )
    actor_type: Mapped[str] = mapped_column(String(10), nullable=False)
    actor_user_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("users.user_id", name="fk_audit_events_actor"),
        nullable=True,
    )
    incident_id: Mapped[int | None] = mapped_column(
        BigInteger,
        ForeignKey("incidents.incident_id", name="fk_audit_events_incident"),
        nullable=True,
    )
    entity_type: Mapped[str] = mapped_column(String(40), nullable=False)
    entity_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    action: Mapped[str] = mapped_column(String(60), nullable=False)
    correlation_id: Mapped[UUID] = mapped_column(UNIQUEIDENTIFIER(as_uuid=True), nullable=False)
    details_json: Mapped[str | None] = mapped_column(NVARCHAR(None), nullable=True)
