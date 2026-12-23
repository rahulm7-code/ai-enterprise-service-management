"""Create identity and policy foundation.

Revision ID: 0001_identity_policy
Revises: None
"""

import sqlalchemy as sa
from sqlalchemy.dialects import mssql

from alembic import op

revision = "0001_identity_policy"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create the six foundational tables in dependency order."""
    op.create_table(
        "users",
        sa.Column("user_id", sa.BigInteger(), sa.Identity(start=1, increment=1), nullable=False),
        sa.Column("email", sa.Unicode(254), nullable=False),
        sa.Column("display_name", sa.Unicode(120), nullable=False),
        sa.Column("password_hash", sa.Unicode(512), nullable=False),
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("1"), nullable=False),
        sa.Column(
            "created_at",
            mssql.DATETIME2(precision=3),
            server_default=sa.text("SYSUTCDATETIME()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("user_id", name="pk_users"),
        sa.UniqueConstraint("email", name="uq_users_email"),
        sa.CheckConstraint("role IN ('EMPLOYEE', 'ANALYST', 'MANAGER')", name="ck_users_role"),
    )
    op.create_table(
        "support_teams",
        sa.Column("team_id", sa.BigInteger(), sa.Identity(start=1, increment=1), nullable=False),
        sa.Column("team_code", sa.String(40), nullable=False),
        sa.Column("name", sa.Unicode(120), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("1"), nullable=False),
        sa.PrimaryKeyConstraint("team_id", name="pk_support_teams"),
        sa.UniqueConstraint("team_code", name="uq_support_teams_team_code"),
    )
    op.create_table(
        "policy_versions",
        sa.Column(
            "policy_version_id",
            sa.BigInteger(),
            sa.Identity(start=1, increment=1),
            nullable=False,
        ),
        sa.Column("version_no", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(12), nullable=False),
        sa.Column("published_at", mssql.DATETIME2(precision=3), nullable=True),
        sa.Column("description", sa.Unicode(500), nullable=False),
        sa.PrimaryKeyConstraint("policy_version_id", name="pk_policy_versions"),
        sa.UniqueConstraint("version_no", name="uq_policy_versions_version_no"),
        sa.CheckConstraint("version_no > 0", name="ck_policy_versions_version_no"),
        sa.CheckConstraint(
            "status IN ('DRAFT', 'ACTIVE', 'RETIRED')",
            name="ck_policy_versions_status",
        ),
        sa.CheckConstraint(
            "(status = 'DRAFT' AND published_at IS NULL) OR "
            "(status IN ('ACTIVE', 'RETIRED') AND published_at IS NOT NULL)",
            name="ck_policy_versions_published_at",
        ),
    )
    op.create_index(
        "ux_policy_versions_one_active",
        "policy_versions",
        ["status"],
        unique=True,
        mssql_where=sa.text("status = 'ACTIVE'"),
    )
    op.create_table(
        "priority_rules",
        sa.Column(
            "priority_rule_id",
            sa.BigInteger(),
            sa.Identity(start=1, increment=1),
            nullable=False,
        ),
        sa.Column("policy_version_id", sa.BigInteger(), nullable=False),
        sa.Column("impact", sa.String(10), nullable=False),
        sa.Column("urgency", sa.String(10), nullable=False),
        sa.Column("priority", sa.String(2), nullable=False),
        sa.PrimaryKeyConstraint("priority_rule_id", name="pk_priority_rules"),
        sa.ForeignKeyConstraint(
            ["policy_version_id"],
            ["policy_versions.policy_version_id"],
            name="fk_priority_rules_policy_version",
        ),
        sa.UniqueConstraint(
            "policy_version_id",
            "impact",
            "urgency",
            name="uq_priority_rules_policy_impact_urgency",
        ),
        sa.CheckConstraint("impact IN ('HIGH', 'MEDIUM', 'LOW')", name="ck_priority_rules_impact"),
        sa.CheckConstraint(
            "urgency IN ('HIGH', 'MEDIUM', 'LOW')",
            name="ck_priority_rules_urgency",
        ),
        sa.CheckConstraint(
            "priority IN ('P1', 'P2', 'P3', 'P4')",
            name="ck_priority_rules_priority",
        ),
    )
    op.create_table(
        "routing_rules",
        sa.Column(
            "routing_rule_id",
            sa.BigInteger(),
            sa.Identity(start=1, increment=1),
            nullable=False,
        ),
        sa.Column("policy_version_id", sa.BigInteger(), nullable=False),
        sa.Column("category", sa.String(30), nullable=False),
        sa.Column("suggested_team_id", sa.BigInteger(), nullable=False),
        sa.PrimaryKeyConstraint("routing_rule_id", name="pk_routing_rules"),
        sa.ForeignKeyConstraint(
            ["policy_version_id"],
            ["policy_versions.policy_version_id"],
            name="fk_routing_rules_policy_version",
        ),
        sa.ForeignKeyConstraint(
            ["suggested_team_id"],
            ["support_teams.team_id"],
            name="fk_routing_rules_support_team",
        ),
        sa.UniqueConstraint(
            "policy_version_id",
            "category",
            name="uq_routing_rules_policy_category",
        ),
        sa.CheckConstraint(
            "category IN ('IDENTITY_ACCESS', 'NETWORK', 'APPLICATION', 'OTHER')",
            name="ck_routing_rules_category",
        ),
    )
    op.create_table(
        "sla_targets",
        sa.Column(
            "sla_target_id",
            sa.BigInteger(),
            sa.Identity(start=1, increment=1),
            nullable=False,
        ),
        sa.Column("policy_version_id", sa.BigInteger(), nullable=False),
        sa.Column("priority", sa.String(2), nullable=False),
        sa.Column("resolution_hours", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("sla_target_id", name="pk_sla_targets"),
        sa.ForeignKeyConstraint(
            ["policy_version_id"],
            ["policy_versions.policy_version_id"],
            name="fk_sla_targets_policy_version",
        ),
        sa.UniqueConstraint("policy_version_id", "priority", name="uq_sla_targets_policy_priority"),
        sa.CheckConstraint("priority IN ('P1', 'P2', 'P3', 'P4')", name="ck_sla_targets_priority"),
        sa.CheckConstraint("resolution_hours > 0", name="ck_sla_targets_resolution_hours"),
    )


def downgrade() -> None:
    """Remove the foundation only from the disposable test database."""
    if op.get_bind().scalar(sa.text("SELECT DB_NAME()")) != "ServiceFlowAI_Test":
        raise RuntimeError("Downgrade is allowed only on ServiceFlowAI_Test")

    op.drop_table("sla_targets")
    op.drop_table("routing_rules")
    op.drop_table("priority_rules")
    op.drop_index("ux_policy_versions_one_active", table_name="policy_versions")
    op.drop_table("policy_versions")
    op.drop_table("support_teams")
    op.drop_table("users")
