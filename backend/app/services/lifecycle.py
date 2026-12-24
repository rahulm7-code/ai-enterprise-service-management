"""Versioned lifecycle commands, deterministic policy and authorized history."""

import json
from datetime import timedelta
from typing import get_args

from sqlalchemy import func, select, true, update
from sqlalchemy.exc import SQLAlchemyError

from app.core.errors import ServiceError, core_unavailable
from app.models import AuditEvent, Incident, IncidentResolution, SupportTeam
from app.schemas.auth import UserSummary
from app.schemas.incidents import (
    Category,
    CommentKind,
    IncidentDetail,
    IncidentStatus,
    Priority,
    VerifiedLevel,
)
from app.schemas.lifecycle import (
    AssignmentCommand,
    AssignmentReason,
    AuditPage,
    AuditView,
    ReopenCommand,
    ReopenReason,
    ResolveCommand,
    StaffResolutionPage,
    StaffResolutionView,
    TriageCommand,
    TriageResult,
    VersionedCommand,
)
from app.services.incidents import IncidentService, record_audit, stale_version, utc_now
from app.services.policy import evaluate_policy, routing_target

ACTIVE = ("NEW", "ASSIGNED", "IN_PROGRESS")


def require_role(user: UserSummary, *roles: str) -> None:
    if user.role not in roles:
        raise ServiceError(403, "FORBIDDEN", "Insufficient role for this operation")


def require_state(incident: Incident, *states: str) -> None:
    if incident.status not in states:
        raise ServiceError(409, "INVALID_TRANSITION", "Operation is not allowed in this state")


def require_version(incident: Incident, expected: int) -> None:
    if incident.version_no != expected:
        raise stale_version()
    if expected >= 2147483647:
        raise ServiceError(409, "VERSION_LIMIT", "Incident version limit reached")


def assignment_guard(incident: Incident, team_id: int, suggested_id: int, reason: str | None):
    require_state(incident, *ACTIVE)
    if (
        incident.priority_review_required
        or incident.category is None
        or incident.verified_impact is None
        or incident.verified_urgency is None
    ):
        raise ServiceError(409, "TRIAGE_REQUIRED", "Confirm category and priority first")
    if incident.assigned_team_id == team_id:
        raise ServiceError(409, "NO_CHANGE", "Incident is already assigned to this team")
    if (incident.assigned_team_id is not None or team_id != suggested_id) and reason is None:
        raise ServiceError(409, "REASON_REQUIRED", "Override or reassignment needs a reason")


_ENUM_VALUES = {
    "previous_status": get_args(IncidentStatus),
    "status": get_args(IncidentStatus),
    "previous_category": get_args(Category),
    "category": get_args(Category),
    "previous_priority": get_args(Priority),
    "priority": get_args(Priority),
    "verified_impact": get_args(VerifiedLevel),
    "verified_urgency": get_args(VerifiedLevel),
    "comment_kind": get_args(CommentKind),
    "root_cause_status": ("CONFIRMED", "UNCONFIRMED"),
    "assignment_reason": get_args(AssignmentReason),
    "reopen_reason": get_args(ReopenReason),
}
_ID_KEYS = {
    "policy_version_id", "related_incident_id", "version_no", "previous_version",
    "resolution_hours", "previous_team_id", "assigned_team_id", "suggested_team_id",
    "resolution_id",
}
_BOOL_KEYS = {"priority_review_required", "routing_override", "suggested_team_active"}


def redact_details(raw: str | None) -> dict:
    """Default-deny unknown metadata and arbitrary strings in the audit API."""
    try:
        data = json.loads(raw or "{}")
    except (ValueError, TypeError):
        return {}
    if not isinstance(data, dict):
        return {}
    result = {}
    for key, value in data.items():
        if key in _ENUM_VALUES and (value is None or value in _ENUM_VALUES[key]):
            result[key] = value
        elif key in _ID_KEYS and (value is None or type(value) is int):
            result[key] = value
        elif key in _BOOL_KEYS and type(value) is bool:
            result[key] = value
    return result


class LifecycleService(IncidentService):
    """All workflow writes use a guarded UPDATE, audit, and one commit."""

    def _load(self, user, incident_id, command):
        incident = self._visible(user, incident_id)
        require_version(incident, command.expected_version)
        return incident

    def _apply(
        self, user, incident, command, action, values, details=None, resolution=None,
    ) -> IncidentDetail:
        # Capture the prior version and state before refreshing the ORM object.
        now = max(utc_now(), incident.updated_at)
        previous = incident.status
        next_version = command.expected_version + 1
        incident_id = incident.incident_id
        changed = self.session.execute(
            update(Incident)
            .where(
                Incident.incident_id == incident_id,
                Incident.version_no == command.expected_version,
                Incident.status == previous,
            )
            .values(**values, version_no=next_version, updated_at=now)
            .returning(Incident.version_no)
            .execution_options(synchronize_session=False)
        ).scalar_one_or_none()
        if changed is None:
            raise stale_version()
        try:
            metadata = {
                "previous_version": command.expected_version,
                "version_no": changed,
                "previous_status": previous,
                "status": values.get("status", previous),
                "policy_version_id": incident.policy_version_id,
                **(details or {}),
            }
            entity_type, entity_id = "INCIDENT", incident_id
            if resolution is not None:
                self.session.add(resolution)
                self.session.flush()
                entity_type, entity_id = "INCIDENT_RESOLUTION", resolution.resolution_id
                metadata["resolution_id"] = resolution.resolution_id
            record_audit(
                self.session, user, incident_id, action, entity_type, entity_id, metadata, now,
            )
            self.session.flush()
            self.session.refresh(incident)
            result = self._detail(incident)
            self.session.commit()
            return result
        except Exception:
            # After a successful UPDATE, no later error may commit partial business state.
            self.session.rollback()
            raise

    def triage(self, user, incident_id: int, command: TriageCommand) -> TriageResult:
        require_role(user, "ANALYST")
        try:
            incident = self._load(user, incident_id, command)
            require_state(incident, *ACTIVE)
            decision = evaluate_policy(
                self.session, incident.policy_version_id, command.category,
                command.verified_impact, command.verified_urgency,
            )
            result = self._apply(
                user, incident, command, "TRIAGED",
                {
                    "category": command.category,
                    "verified_impact": command.verified_impact,
                    "verified_urgency": command.verified_urgency,
                    "priority": decision.priority,
                    "priority_review_required": False,
                    "resolution_due_at": incident.created_at + timedelta(
                        hours=decision.resolution_hours
                    ),
                },
                {
                    "previous_category": incident.category,
                    "category": command.category,
                    "previous_priority": incident.priority,
                    "priority": decision.priority,
                    "verified_impact": command.verified_impact,
                    "verified_urgency": command.verified_urgency,
                    "priority_review_required": False,
                    "resolution_hours": decision.resolution_hours,
                    "suggested_team_id": decision.routing.team_id,
                    "suggested_team_active": decision.routing.active,
                },
            )
            return TriageResult(
                **result.model_dump(),
                suggested_team_id=decision.routing.team_id,
                suggested_team_active=decision.routing.active,
            )
        except SQLAlchemyError:
            self.session.rollback()
            raise core_unavailable() from None

    def assign(self, user, incident_id: int, command: AssignmentCommand) -> IncidentDetail:
        require_role(user, "ANALYST", "MANAGER")
        try:
            incident = self._load(user, incident_id, command)
            require_state(incident, *ACTIVE)
            if incident.priority_review_required or incident.category is None:
                raise ServiceError(409, "TRIAGE_REQUIRED", "Confirm category and priority first")
            suggested = routing_target(self.session, incident.policy_version_id, incident.category)
            assignment_guard(incident, command.team_id, suggested.team_id, command.reason)
            active = self.session.scalar(
                select(SupportTeam.team_id)
                .where(SupportTeam.team_id == command.team_id, SupportTeam.is_active == true())
            )
            if active is None:
                raise ServiceError(409, "TEAM_UNAVAILABLE", "Support team is absent or inactive")
            return self._apply(
                user, incident, command,
                "ASSIGNED" if incident.status == "NEW" else "REASSIGNED",
                {
                    "assigned_team_id": command.team_id,
                    "status": "ASSIGNED" if incident.status == "NEW" else incident.status,
                },
                {
                    "previous_team_id": incident.assigned_team_id,
                    "assigned_team_id": command.team_id,
                    "suggested_team_id": suggested.team_id,
                    "routing_override": command.team_id != suggested.team_id,
                    "assignment_reason": command.reason,
                },
            )
        except SQLAlchemyError:
            self.session.rollback()
            raise core_unavailable() from None

    def start(self, user, incident_id: int, command: VersionedCommand) -> IncidentDetail:
        return self._transition(
            user, incident_id, command, "ANALYST", "ASSIGNED", "IN_PROGRESS", "STARTED"
        )

    def resolve(self, user, incident_id: int, command: ResolveCommand) -> IncidentDetail:
        require_role(user, "ANALYST")
        try:
            incident = self._load(user, incident_id, command)
            require_state(incident, "IN_PROGRESS")
            now = max(utc_now(), incident.updated_at)
            resolution = IncidentResolution(
                incident_id=incident_id,
                resolved_by=user.user_id,
                summary=command.summary,
                root_cause_status=command.root_cause_status,
                root_cause=command.root_cause,
                evidence=command.evidence,
                resolved_at=now,
            )
            return self._apply(
                user, incident, command, "RESOLVED",
                {"status": "RESOLVED", "resolved_at": now},
                {"root_cause_status": command.root_cause_status},
                resolution=resolution,
            )
        except SQLAlchemyError:
            self.session.rollback()
            raise core_unavailable() from None

    def reopen(self, user, incident_id: int, command: ReopenCommand) -> IncidentDetail:
        return self._transition(
            user, incident_id, command, "ANALYST", "RESOLVED", "IN_PROGRESS", "REOPENED",
            values={"resolved_at": None},
            details={"reopen_reason": command.reason},
        )

    def close(self, user, incident_id: int, command: VersionedCommand) -> IncidentDetail:
        return self._transition(
            user, incident_id, command, "MANAGER", "RESOLVED", "CLOSED", "CLOSED",
        )

    def _transition(
        self, user, incident_id, command, role, before, after, action,
        values=None, details=None,
    ) -> IncidentDetail:
        require_role(user, role)
        try:
            incident = self._load(user, incident_id, command)
            require_state(incident, before)
            changes = {"status": after, **(values or {})}
            if after == "CLOSED":
                changes["closed_at"] = max(utc_now(), incident.updated_at, incident.resolved_at)
            return self._apply(user, incident, command, action, changes, details)
        except SQLAlchemyError:
            self.session.rollback()
            raise core_unavailable() from None

    def audits(self, user, incident_id: int, offset: int, limit: int) -> AuditPage:
        require_role(user, "ANALYST", "MANAGER")
        try:
            self._visible(user, incident_id)
            statement = select(AuditEvent).where(AuditEvent.incident_id == incident_id)
            total = self.session.scalar(select(func.count()).select_from(statement.subquery()))
            events = self.session.scalars(
                statement.order_by(AuditEvent.occurred_at, AuditEvent.audit_event_id)
                .offset(offset).limit(limit)
            )
            items = []
            for event in events:
                values = {
                    column.name: getattr(event, column.name)
                    for column in AuditEvent.__table__.columns
                    if column.name != "details_json"
                }
                items.append(AuditView(**values, details=redact_details(event.details_json)))
            return AuditPage(items=items, total=total or 0, offset=offset, limit=limit)
        except SQLAlchemyError:
            raise core_unavailable() from None

    def resolutions(self, user, incident_id: int, offset: int, limit: int) -> StaffResolutionPage:
        require_role(user, "ANALYST", "MANAGER")
        try:
            self._visible(user, incident_id)
            statement = select(IncidentResolution).where(
                IncidentResolution.incident_id == incident_id
            )
            total = self.session.scalar(select(func.count()).select_from(statement.subquery()))
            rows = self.session.scalars(
                statement.order_by(IncidentResolution.resolved_at, IncidentResolution.resolution_id)
                .offset(offset).limit(limit)
            )
            return StaffResolutionPage(
                items=[StaffResolutionView.model_validate(row) for row in rows],
                total=total or 0, offset=offset, limit=limit,
            )
        except SQLAlchemyError:
            raise core_unavailable() from None
