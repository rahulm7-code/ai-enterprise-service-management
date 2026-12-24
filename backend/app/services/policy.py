"""Resolve policy-version-specific priority, SLA and team recommendations from SQL."""

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import core_unavailable
from app.models import PolicyVersion, PriorityRule, RoutingRule, SlaTarget, SupportTeam
from app.schemas.incidents import Category, Priority, VerifiedLevel


@dataclass(frozen=True)
class RoutingDecision:
    team_id: int
    active: bool


@dataclass(frozen=True)
class PolicyDecision:
    priority: Priority
    resolution_hours: int
    routing: RoutingDecision


def routing_target(session: Session, policy_id: int, category: Category) -> RoutingDecision:
    row = session.execute(
        select(RoutingRule.suggested_team_id, SupportTeam.is_active)
        .join(SupportTeam, SupportTeam.team_id == RoutingRule.suggested_team_id)
        .join(PolicyVersion, PolicyVersion.policy_version_id == RoutingRule.policy_version_id)
        .where(
            RoutingRule.policy_version_id == policy_id,
            RoutingRule.category == category,
            PolicyVersion.status.in_(("ACTIVE", "RETIRED")),
        )
    ).one_or_none()
    if row is None:
        raise core_unavailable()
    return RoutingDecision(team_id=row.suggested_team_id, active=row.is_active)


def evaluate_policy(
    session: Session,
    policy_id: int,
    category: Category,
    impact: VerifiedLevel,
    urgency: VerifiedLevel,
) -> PolicyDecision:
    row = session.execute(
        select(PriorityRule.priority, SlaTarget.resolution_hours)
        .join(
            SlaTarget,
            (SlaTarget.policy_version_id == PriorityRule.policy_version_id)
            & (SlaTarget.priority == PriorityRule.priority),
        )
        .join(PolicyVersion, PolicyVersion.policy_version_id == PriorityRule.policy_version_id)
        .where(
            PriorityRule.policy_version_id == policy_id,
            PriorityRule.impact == impact,
            PriorityRule.urgency == urgency,
            PolicyVersion.status.in_(("ACTIVE", "RETIRED")),
        )
    ).one_or_none()
    if row is None:
        raise core_unavailable()
    return PolicyDecision(
        priority=row.priority,
        resolution_hours=row.resolution_hours,
        routing=routing_target(session, policy_id, category),
    )
