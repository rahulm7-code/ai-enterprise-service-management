"""Create incident lifecycle and audit persistence.

Revision ID: 0002_incident_foundation
Revises: 0001_identity_policy
"""

import sqlalchemy as sa
from sqlalchemy.dialects import mssql

from alembic import op

revision = "0002_incident_foundation"
down_revision = "0001_identity_policy"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "incidents",
        sa.Column(
            "incident_id", sa.BigInteger(), sa.Identity(start=1, increment=1), nullable=False
        ),
        sa.Column("requester_id", sa.BigInteger(), nullable=False),
        sa.Column("subject", sa.Unicode(200), nullable=False),
        sa.Column("description", mssql.NVARCHAR(None), nullable=False),
        sa.Column("status", sa.String(15), server_default=sa.text("'NEW'"), nullable=False),
        sa.Column("category", sa.String(30), nullable=True),
        sa.Column("assigned_team_id", sa.BigInteger(), nullable=True),
        sa.Column("reported_impact", sa.String(10), nullable=False),
        sa.Column("reported_urgency", sa.String(10), nullable=False),
        sa.Column("verified_impact", sa.String(10), nullable=True),
        sa.Column("verified_urgency", sa.String(10), nullable=True),
        sa.Column("priority", sa.String(2), server_default=sa.text("'P3'"), nullable=False),
        sa.Column(
            "priority_review_required",
            sa.Boolean(),
            server_default=sa.text("1"),
            nullable=False,
        ),
        sa.Column("policy_version_id", sa.BigInteger(), nullable=False),
        sa.Column("resolution_due_at", mssql.DATETIME2(precision=3), nullable=False),
        sa.Column("resolved_at", mssql.DATETIME2(precision=3), nullable=True),
        sa.Column("closed_at", mssql.DATETIME2(precision=3), nullable=True),
        sa.Column("related_incident_id", sa.BigInteger(), nullable=True),
        sa.Column("version_no", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column(
            "created_at",
            mssql.DATETIME2(precision=3),
            server_default=sa.text("SYSUTCDATETIME()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            mssql.DATETIME2(precision=3),
            server_default=sa.text("SYSUTCDATETIME()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("incident_id", name="pk_incidents"),
        sa.ForeignKeyConstraint(["requester_id"], ["users.user_id"], name="fk_incidents_requester"),
        sa.ForeignKeyConstraint(
            ["assigned_team_id"],
            ["support_teams.team_id"],
            name="fk_incidents_assigned_team",
        ),
        sa.ForeignKeyConstraint(
            ["policy_version_id"],
            ["policy_versions.policy_version_id"],
            name="fk_incidents_policy_version",
        ),
        sa.ForeignKeyConstraint(
            ["related_incident_id"],
            ["incidents.incident_id"],
            name="fk_incidents_related_incident",
        ),
        sa.CheckConstraint(
            "LEN(LTRIM(RTRIM(subject))) > 0",
            name="ck_incidents_subject",
        ),
        sa.CheckConstraint(
            "LEN(LTRIM(RTRIM(description))) > 0",
            name="ck_incidents_description",
        ),
        sa.CheckConstraint(
            "status IN ('NEW', 'ASSIGNED', 'IN_PROGRESS', 'RESOLVED', 'CLOSED')",
            name="ck_incidents_status",
        ),
        sa.CheckConstraint(
            "category IS NULL OR category IN ('IDENTITY_ACCESS', 'NETWORK', "
            "'APPLICATION', 'OTHER')",
            name="ck_incidents_category",
        ),
        sa.CheckConstraint(
            "reported_impact IN ('HIGH', 'MEDIUM', 'LOW', 'UNKNOWN')",
            name="ck_incidents_reported_impact",
        ),
        sa.CheckConstraint(
            "reported_urgency IN ('HIGH', 'MEDIUM', 'LOW', 'UNKNOWN')",
            name="ck_incidents_reported_urgency",
        ),
        sa.CheckConstraint(
            "verified_impact IS NULL OR verified_impact IN ('HIGH', 'MEDIUM', "
            "'LOW')",
            name="ck_incidents_verified_impact",
        ),
        sa.CheckConstraint(
            "verified_urgency IS NULL OR verified_urgency IN ('HIGH', 'MEDIUM', "
            "'LOW')",
            name="ck_incidents_verified_urgency",
        ),
        sa.CheckConstraint(
            "priority IN ('P1', 'P2', 'P3', 'P4')",
            name="ck_incidents_priority",
        ),
        sa.CheckConstraint(
            "(priority_review_required = 1 AND verified_impact IS NULL AND "
            "verified_urgency IS NULL AND priority = 'P3') OR "
            "(priority_review_required = 0 AND verified_impact IS NOT NULL AND "
            "verified_urgency IS NOT NULL)",
            name="ck_incidents_priority_review",
        ),
        sa.CheckConstraint(
            "(status = 'NEW' AND assigned_team_id IS NULL) OR (status <> 'NEW' "
            "AND assigned_team_id IS NOT NULL AND category IS NOT NULL AND "
            "priority_review_required = 0)",
            name="ck_incidents_assignment",
        ),
        sa.CheckConstraint(
            "(status IN ('NEW', 'ASSIGNED', 'IN_PROGRESS') AND resolved_at IS "
            "NULL AND closed_at IS NULL) OR (status = 'RESOLVED' AND "
            "resolved_at IS NOT NULL AND closed_at IS NULL) OR (status = "
            "'CLOSED' AND resolved_at IS NOT NULL AND closed_at IS NOT NULL)",
            name="ck_incidents_resolution_state",
        ),
        sa.CheckConstraint(
            "resolution_due_at >= created_at AND updated_at >= created_at AND "
            "(resolved_at IS NULL OR resolved_at >= created_at) AND (closed_at "
            "IS NULL OR closed_at >= resolved_at)",
            name="ck_incidents_timestamps",
        ),
        sa.CheckConstraint(
            "related_incident_id IS NULL OR related_incident_id <> incident_id",
            name="ck_incidents_related_incident",
        ),
        sa.CheckConstraint(
            "version_no > 0",
            name="ck_incidents_version_no",
        ),
    )
    op.create_index("ix_incidents_requester_created", "incidents", ["requester_id", "created_at"])
    op.create_index("ix_incidents_queue", "incidents", ["status", "priority", "created_at"])
    op.create_index("ix_incidents_team_status", "incidents", ["assigned_team_id", "status"])
    op.create_index("ix_incidents_due_status", "incidents", ["resolution_due_at", "status"])
    op.create_table(
        "incident_comments",
        sa.Column("comment_id", sa.BigInteger(), sa.Identity(start=1, increment=1), nullable=False),
        sa.Column("incident_id", sa.BigInteger(), nullable=False),
        sa.Column("author_id", sa.BigInteger(), nullable=False),
        sa.Column("comment_kind", sa.String(20), nullable=False),
        sa.Column("body", mssql.NVARCHAR(None), nullable=False),
        sa.Column(
            "created_at",
            mssql.DATETIME2(precision=3),
            server_default=sa.text("SYSUTCDATETIME()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("comment_id", name="pk_incident_comments"),
        sa.ForeignKeyConstraint(
            ["incident_id"],
            ["incidents.incident_id"],
            name="fk_incident_comments_incident",
        ),
        sa.ForeignKeyConstraint(
            ["author_id"],
            ["users.user_id"],
            name="fk_incident_comments_author",
        ),
        sa.CheckConstraint(
            "comment_kind IN ('COMMENT', 'REOPEN_REQUEST')",
            name="ck_incident_comments_kind",
        ),
        sa.CheckConstraint(
            "LEN(LTRIM(RTRIM(body))) > 0",
            name="ck_incident_comments_body",
        ),
    )
    op.create_index(
        "ix_incident_comments_incident_created",
        "incident_comments",
        ["incident_id", "created_at"],
    )
    op.create_table(
        "incident_resolutions",
        sa.Column(
            "resolution_id",
            sa.BigInteger(),
            sa.Identity(start=1, increment=1),
            nullable=False,
        ),
        sa.Column("incident_id", sa.BigInteger(), nullable=False),
        sa.Column("resolved_by", sa.BigInteger(), nullable=False),
        sa.Column("summary", mssql.NVARCHAR(None), nullable=False),
        sa.Column("root_cause_status", sa.String(15), nullable=False),
        sa.Column("root_cause", mssql.NVARCHAR(None), nullable=True),
        sa.Column("evidence", mssql.NVARCHAR(None), nullable=True),
        sa.Column(
            "resolved_at",
            mssql.DATETIME2(precision=3),
            server_default=sa.text("SYSUTCDATETIME()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("resolution_id", name="pk_incident_resolutions"),
        sa.ForeignKeyConstraint(
            ["incident_id"],
            ["incidents.incident_id"],
            name="fk_incident_resolutions_incident",
        ),
        sa.ForeignKeyConstraint(
            ["resolved_by"],
            ["users.user_id"],
            name="fk_incident_resolutions_resolver",
        ),
        sa.CheckConstraint(
            "LEN(LTRIM(RTRIM(summary))) > 0",
            name="ck_incident_resolutions_summary",
        ),
        sa.CheckConstraint(
            "root_cause_status IN ('CONFIRMED', 'UNCONFIRMED')",
            name="ck_incident_resolutions_root_cause_status",
        ),
        sa.CheckConstraint(
            "root_cause_status = 'UNCONFIRMED' OR (root_cause IS NOT NULL AND "
            "LEN(LTRIM(RTRIM(root_cause))) > 0 AND evidence IS NOT NULL AND "
            "LEN(LTRIM(RTRIM(evidence))) > 0)",
            name="ck_incident_resolutions_confirmed_evidence",
        ),
    )
    op.create_index(
        "ix_incident_resolutions_incident_resolved",
        "incident_resolutions",
        ["incident_id", "resolved_at"],
    )
    op.create_table(
        "audit_events",
        sa.Column(
            "audit_event_id",
            sa.BigInteger(),
            sa.Identity(start=1, increment=1),
            nullable=False,
        ),
        sa.Column(
            "occurred_at",
            mssql.DATETIME2(precision=3),
            server_default=sa.text("SYSUTCDATETIME()"),
            nullable=False,
        ),
        sa.Column("actor_type", sa.String(10), nullable=False),
        sa.Column("actor_user_id", sa.BigInteger(), nullable=True),
        sa.Column("incident_id", sa.BigInteger(), nullable=True),
        sa.Column("entity_type", sa.String(40), nullable=False),
        sa.Column("entity_id", sa.BigInteger(), nullable=False),
        sa.Column("action", sa.String(60), nullable=False),
        sa.Column("correlation_id", mssql.UNIQUEIDENTIFIER(as_uuid=True), nullable=False),
        sa.Column("details_json", mssql.NVARCHAR(None), nullable=True),
        sa.PrimaryKeyConstraint("audit_event_id", name="pk_audit_events"),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.user_id"], name="fk_audit_events_actor"),
        sa.ForeignKeyConstraint(
            ["incident_id"],
            ["incidents.incident_id"],
            name="fk_audit_events_incident",
        ),
        sa.CheckConstraint(
            "(actor_type = 'USER' AND actor_user_id IS NOT NULL) OR (actor_type "
            "= 'SYSTEM' AND actor_user_id IS NULL)",
            name="ck_audit_events_actor",
        ),
        sa.CheckConstraint(
            "LEN(LTRIM(RTRIM(entity_type))) > 0",
            name="ck_audit_events_entity_type",
        ),
        sa.CheckConstraint(
            "entity_id > 0",
            name="ck_audit_events_entity_id",
        ),
        sa.CheckConstraint(
            "LEN(LTRIM(RTRIM(action))) > 0",
            name="ck_audit_events_action",
        ),
        sa.CheckConstraint(
            "details_json IS NULL OR ISJSON(details_json) = 1",
            name="ck_audit_events_details_json",
        ),
    )
    op.create_index(
        "ix_audit_events_incident_occurred",
        "audit_events",
        ["incident_id", "occurred_at"],
    )
    op.create_index(
        "ix_audit_events_entity_occurred",
        "audit_events",
        ["entity_type", "entity_id", "occurred_at"],
    )
    op.create_index("ix_audit_events_correlation", "audit_events", ["correlation_id"])


def downgrade() -> None:
    # Never remove incident history from development; rollback only an empty test schema.
    connection = op.get_bind()
    if connection.scalar(sa.text("SELECT DB_NAME()")) != "ServiceFlowAI_Test":
        raise RuntimeError("Incident schema downgrade is restricted to the test database")
    if connection.scalar(sa.text("SELECT COUNT_BIG(*) FROM dbo.audit_events")):
        raise RuntimeError("Incident schema downgrade requires all four tables to be empty")
    if connection.scalar(sa.text("SELECT COUNT_BIG(*) FROM dbo.incident_resolutions")):
        raise RuntimeError("Incident schema downgrade requires all four tables to be empty")
    if connection.scalar(sa.text("SELECT COUNT_BIG(*) FROM dbo.incident_comments")):
        raise RuntimeError("Incident schema downgrade requires all four tables to be empty")
    if connection.scalar(sa.text("SELECT COUNT_BIG(*) FROM dbo.incidents")):
        raise RuntimeError("Incident schema downgrade requires all four tables to be empty")
    op.drop_table("audit_events")
    op.drop_table("incident_resolutions")
    op.drop_table("incident_comments")
    op.drop_table("incidents")
