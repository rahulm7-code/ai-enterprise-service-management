"""Import mapped classes so Alembic sees their metadata."""

from app.models.identity_policy import (
    PolicyVersion,
    PriorityRule,
    RoutingRule,
    SlaTarget,
    SupportTeam,
    User,
)
from app.models.incidents import AuditEvent, Incident, IncidentComment, IncidentResolution

__all__ = [
    "AuditEvent",
    "Incident",
    "IncidentComment",
    "IncidentResolution",
    "PolicyVersion",
    "PriorityRule",
    "RoutingRule",
    "SlaTarget",
    "SupportTeam",
    "User",
]
