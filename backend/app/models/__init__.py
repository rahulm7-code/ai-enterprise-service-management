"""Import mapped classes so Alembic sees their metadata."""

from app.models.identity_policy import (
    PolicyVersion,
    PriorityRule,
    RoutingRule,
    SlaTarget,
    SupportTeam,
    User,
)

__all__ = [
    "PolicyVersion",
    "PriorityRule",
    "RoutingRule",
    "SlaTarget",
    "SupportTeam",
    "User",
]
