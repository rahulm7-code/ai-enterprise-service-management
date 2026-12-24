"""Authoritative incident intake, ownership-aware reads and versioned shared comments."""

import json
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import func, select, update
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.errors import ServiceError, core_unavailable
from app.models import (
    AuditEvent,
    Incident,
    IncidentComment,
    IncidentResolution,
    PolicyVersion,
    SlaTarget,
)
from app.schemas.auth import UserSummary
from app.schemas.incidents import (
    Category,
    CommentCreate,
    CommentResult,
    CommentView,
    IncidentCreate,
    IncidentDetail,
    IncidentPage,
    IncidentStatus,
    IncidentSummary,
    ResolutionView,
)


def utc_now() -> datetime:
    now = datetime.now(UTC).replace(tzinfo=None)
    # Match DATETIME2(3) without relying on database rounding.
    return now.replace(microsecond=now.microsecond // 1000 * 1000)


def not_found() -> ServiceError:
    return ServiceError(404, "NOT_FOUND", "Incident not found")


def stale_version() -> ServiceError:
    return ServiceError(409, "STALE_VERSION", "Incident changed; refresh before submitting again")


def visible_incidents(user: UserSummary):
    statement = select(Incident)
    if user.role == "EMPLOYEE":
        return statement.where(Incident.requester_id == user.user_id)
    return statement


def summary(incident: Incident) -> IncidentSummary:
    values = {
        column.name: getattr(incident, column.name) for column in Incident.__table__.columns
    }
    values["incident_reference"] = f"INC-{incident.incident_id:08d}"
    return IncidentSummary.model_validate(values)


def record_audit(
    session: Session,
    user: UserSummary,
    incident_id: int,
    action: str,
    entity_type: str,
    entity_id: int,
    details: dict,
    now: datetime,
) -> None:
    """Write structured, allowlisted metadata, never raw ticket or comment text."""
    session.add(
        AuditEvent(
            occurred_at=now,
            actor_type="USER",
            actor_user_id=user.user_id,
            incident_id=incident_id,
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            correlation_id=uuid4(),
            details_json=json.dumps(details, separators=(",", ":")),
        )
    )


class IncidentService:
    def __init__(self, session: Session) -> None:
        self.session = session

    def _visible(self, user: UserSummary, incident_id: int) -> Incident:
        incident = self.session.scalar(
            visible_incidents(user).where(Incident.incident_id == incident_id)
        )
        if incident is None:
            raise not_found()
        return incident

    def _detail(self, incident: Incident) -> IncidentDetail:
        comments = self.session.scalars(
            select(IncidentComment)
            .where(IncidentComment.incident_id == incident.incident_id)
            .order_by(IncidentComment.created_at, IncidentComment.comment_id)
        )
        comment_views = [CommentView.model_validate(comment) for comment in comments]
        resolutions = self.session.scalars(
            select(IncidentResolution)
            .where(IncidentResolution.incident_id == incident.incident_id)
            .order_by(IncidentResolution.resolved_at, IncidentResolution.resolution_id)
        )
        return IncidentDetail(
            **summary(incident).model_dump(),
            description=incident.description,
            comments=comment_views,
            resolutions=[ResolutionView.model_validate(resolution) for resolution in resolutions],
        )

    def create(self, user: UserSummary, command: IncidentCreate) -> IncidentDetail:
        if user.role != "EMPLOYEE":
            raise ServiceError(403, "FORBIDDEN", "Only employees can submit incidents")
        try:
            if command.related_incident_id is not None:
                related = self._visible(user, command.related_incident_id)
                if related.status != "CLOSED":
                    raise ServiceError(409, "INVALID_TRANSITION", "Related incident must be closed")
            target = self.session.execute(
                select(PolicyVersion.policy_version_id, SlaTarget.resolution_hours)
                .join(SlaTarget, SlaTarget.policy_version_id == PolicyVersion.policy_version_id)
                .where(PolicyVersion.status == "ACTIVE", SlaTarget.priority == "P3")
            ).one_or_none()
            if target is None:
                raise core_unavailable()
            now = utc_now()
            incident = Incident(
                requester_id=user.user_id,
                subject=command.subject,
                description=command.description,
                status="NEW",
                reported_impact=command.reported_impact,
                reported_urgency=command.reported_urgency,
                priority="P3",
                priority_review_required=True,
                policy_version_id=target.policy_version_id,
                resolution_due_at=now + timedelta(hours=target.resolution_hours),
                related_incident_id=command.related_incident_id,
                version_no=1,
                created_at=now,
                updated_at=now,
            )
            self.session.add(incident)
            self.session.flush()
            record_audit(
                self.session, user, incident.incident_id, "CREATED", "INCIDENT",
                incident.incident_id,
                {
                    "priority": "P3",
                    "priority_review_required": True,
                    "policy_version_id": incident.policy_version_id,
                    "resolution_hours": target.resolution_hours,
                    "related_incident_id": incident.related_incident_id,
                    "version_no": 1,
                },
                now,
            )
            self.session.flush()
            result = self._detail(incident)
            self.session.commit()
            return result
        except SQLAlchemyError:
            self.session.rollback()
            raise core_unavailable() from None

    def get(self, user: UserSummary, incident_id: int) -> IncidentDetail:
        try:
            return self._detail(self._visible(user, incident_id))
        except SQLAlchemyError:
            raise core_unavailable() from None

    def list(
        self,
        user: UserSummary,
        offset: int,
        limit: int,
        status: IncidentStatus | None,
        category: Category | None,
        team_id: int | None,
    ) -> IncidentPage:
        try:
            statement = visible_incidents(user)
            if status is not None:
                statement = statement.where(Incident.status == status)
            if category is not None:
                statement = statement.where(Incident.category == category)
            if team_id is not None:
                statement = statement.where(Incident.assigned_team_id == team_id)
            total = self.session.scalar(select(func.count()).select_from(statement.subquery()))
            rows = self.session.scalars(
                statement.order_by(Incident.created_at.desc(), Incident.incident_id.desc())
                .offset(offset).limit(limit)
            )
            return IncidentPage(
                items=[summary(incident) for incident in rows],
                offset=offset, limit=limit, total=total or 0,
            )
        except SQLAlchemyError:
            raise core_unavailable() from None

    def add_comment(
        self, user: UserSummary, incident_id: int, command: CommentCreate
    ) -> CommentResult:
        try:
            incident = self._visible(user, incident_id)
            if incident.version_no != command.expected_version:
                raise stale_version()
            if command.comment_kind == "REOPEN_REQUEST" and user.role != "EMPLOYEE":
                raise ServiceError(403, "FORBIDDEN", "Only the requester can request reopening")
            if incident.status == "CLOSED":
                raise ServiceError(409, "INVALID_TRANSITION", "Closed incidents are read-only")
            if command.comment_kind == "REOPEN_REQUEST" and incident.status != "RESOLVED":
                raise ServiceError(409, "INVALID_TRANSITION", "Only resolved incidents can reopen")
            now = max(utc_now(), incident.updated_at)
            next_version = command.expected_version + 1
            if next_version > 2147483647:
                raise ServiceError(409, "VERSION_LIMIT", "Incident version limit reached")
            statement = update(Incident).where(
                Incident.incident_id == incident_id,
                Incident.version_no == command.expected_version,
                Incident.status == incident.status,
            )
            if user.role == "EMPLOYEE":
                statement = statement.where(Incident.requester_id == user.user_id)
            # OUTPUT verifies the actual conditional update, independent of driver rowcount.
            changed = self.session.execute(
                statement.values(version_no=next_version, updated_at=now)
                .returning(Incident.version_no)
                .execution_options(synchronize_session=False)
            ).scalar_one_or_none()
            if changed is None:
                raise stale_version()
            comment = IncidentComment(
                incident_id=incident_id,
                author_id=user.user_id,
                comment_kind=command.comment_kind,
                body=command.body,
                created_at=now,
            )
            self.session.add(comment)
            self.session.flush()
            record_audit(
                self.session, user, incident_id, "COMMENT_ADDED", "INCIDENT_COMMENT",
                comment.comment_id,
                {
                    "comment_kind": command.comment_kind,
                    "previous_version": command.expected_version,
                    "version_no": changed,
                },
                now,
            )
            self.session.flush()
            result = CommentResult(
                incident_id=incident_id,
                version_no=changed,
                comment=CommentView.model_validate(comment),
            )
            self.session.commit()
            return result
        except SQLAlchemyError:
            self.session.rollback()
            raise core_unavailable() from None
