"""Identity and immutable-policy schema for the first application increment."""

from datetime import datetime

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
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.mssql import DATETIME2
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("email", name="uq_users_email"),
        CheckConstraint("role IN ('EMPLOYEE', 'ANALYST', 'MANAGER')", name="ck_users_role"),
    )

    user_id: Mapped[int] = mapped_column(
        BigInteger,
        Identity(start=1, increment=1),
        primary_key=True,
        nullable=False,
    )
    email: Mapped[str] = mapped_column(Unicode(254), nullable=False)
    display_name: Mapped[str] = mapped_column(Unicode(120), nullable=False)
    password_hash: Mapped[str] = mapped_column(Unicode(512), nullable=False)
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("1"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DATETIME2(precision=3),
        server_default=text("SYSUTCDATETIME()"),
        nullable=False,
    )


class SupportTeam(Base):
    __tablename__ = "support_teams"
    __table_args__ = (
        UniqueConstraint("team_code", name="uq_support_teams_team_code"),
    )

    team_id: Mapped[int] = mapped_column(
        BigInteger,
        Identity(start=1, increment=1),
        primary_key=True,
        nullable=False,
    )
    team_code: Mapped[str] = mapped_column(String(40), nullable=False)
    name: Mapped[str] = mapped_column(Unicode(120), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("1"), nullable=False)


class PolicyVersion(Base):
    __tablename__ = "policy_versions"
    __table_args__ = (
        UniqueConstraint("version_no", name="uq_policy_versions_version_no"),
        CheckConstraint("version_no > 0", name="ck_policy_versions_version_no"),
        CheckConstraint(
            "status IN ('DRAFT', 'ACTIVE', 'RETIRED')",
            name="ck_policy_versions_status",
        ),
        CheckConstraint(
            "(status = 'DRAFT' AND published_at IS NULL) OR "
            "(status IN ('ACTIVE', 'RETIRED') AND published_at IS NOT NULL)",
            name="ck_policy_versions_published_at",
        ),
        Index(
            "ux_policy_versions_one_active",
            "status",
            unique=True,
            mssql_where=text("status = 'ACTIVE'"),
        ),
    )

    policy_version_id: Mapped[int] = mapped_column(
        BigInteger,
        Identity(start=1, increment=1),
        primary_key=True,
        nullable=False,
    )
    version_no: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(12), nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(DATETIME2(precision=3), nullable=True)
    description: Mapped[str] = mapped_column(Unicode(500), nullable=False)


class PriorityRule(Base):
    __tablename__ = "priority_rules"
    __table_args__ = (
        UniqueConstraint(
            "policy_version_id",
            "impact",
            "urgency",
            name="uq_priority_rules_policy_impact_urgency",
        ),
        CheckConstraint("impact IN ('HIGH', 'MEDIUM', 'LOW')", name="ck_priority_rules_impact"),
        CheckConstraint("urgency IN ('HIGH', 'MEDIUM', 'LOW')", name="ck_priority_rules_urgency"),
        CheckConstraint("priority IN ('P1', 'P2', 'P3', 'P4')", name="ck_priority_rules_priority"),
    )

    priority_rule_id: Mapped[int] = mapped_column(
        BigInteger,
        Identity(start=1, increment=1),
        primary_key=True,
        nullable=False,
    )
    policy_version_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("policy_versions.policy_version_id", name="fk_priority_rules_policy_version"),
        nullable=False,
    )
    impact: Mapped[str] = mapped_column(String(10), nullable=False)
    urgency: Mapped[str] = mapped_column(String(10), nullable=False)
    priority: Mapped[str] = mapped_column(String(2), nullable=False)


class RoutingRule(Base):
    __tablename__ = "routing_rules"
    __table_args__ = (
        UniqueConstraint("policy_version_id", "category", name="uq_routing_rules_policy_category"),
        CheckConstraint(
            "category IN ('IDENTITY_ACCESS', 'NETWORK', 'APPLICATION', 'OTHER')",
            name="ck_routing_rules_category",
        ),
    )

    routing_rule_id: Mapped[int] = mapped_column(
        BigInteger,
        Identity(start=1, increment=1),
        primary_key=True,
        nullable=False,
    )
    policy_version_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("policy_versions.policy_version_id", name="fk_routing_rules_policy_version"),
        nullable=False,
    )
    category: Mapped[str] = mapped_column(String(30), nullable=False)
    suggested_team_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("support_teams.team_id", name="fk_routing_rules_support_team"),
        nullable=False,
    )


class SlaTarget(Base):
    __tablename__ = "sla_targets"
    __table_args__ = (
        UniqueConstraint("policy_version_id", "priority", name="uq_sla_targets_policy_priority"),
        CheckConstraint("priority IN ('P1', 'P2', 'P3', 'P4')", name="ck_sla_targets_priority"),
        CheckConstraint("resolution_hours > 0", name="ck_sla_targets_resolution_hours"),
    )

    sla_target_id: Mapped[int] = mapped_column(
        BigInteger,
        Identity(start=1, increment=1),
        primary_key=True,
        nullable=False,
    )
    policy_version_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("policy_versions.policy_version_id", name="fk_sla_targets_policy_version"),
        nullable=False,
    )
    priority: Mapped[str] = mapped_column(String(2), nullable=False)
    resolution_hours: Mapped[int] = mapped_column(Integer, nullable=False)
