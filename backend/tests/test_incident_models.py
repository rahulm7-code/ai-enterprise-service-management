"""Offline relational contract tests (live SQL checks are a separate command)."""

from sqlalchemy.dialects import mssql
from sqlalchemy.schema import CreateTable

from app.models import AuditEvent, Incident, IncidentComment, IncidentResolution

TABLES = [model.__table__ for model in (Incident, IncidentComment, IncidentResolution, AuditEvent)]


def test_incident_foreign_keys_and_delete_policy():
    assert {fk.target_fullname for fk in Incident.__table__.foreign_keys} == {
        "users.user_id",
        "support_teams.team_id",
        "policy_versions.policy_version_id",
        "incidents.incident_id",
    }
    for table in TABLES:
        assert len(table.primary_key.columns) == 1
        assert all(fk.ondelete is None for fk in table.foreign_keys)


def test_sql_server_ddl_types():
    for table in TABLES:
        ddl = str(CreateTable(table).compile(dialect=mssql.dialect())).upper()
        assert "BIGINT" in ddl
        assert "IDENTITY" in ddl
        assert "NVARCHAR(MAX)" in ddl
        assert "DATETIME2(3)" in ddl
    audit_ddl = str(CreateTable(AuditEvent.__table__).compile(dialect=mssql.dialect()))
    assert "UNIQUEIDENTIFIER" in audit_ddl.upper()


def test_workflow_invariants_named():
    for table, names in [
        (Incident.__table__, ["priority_review", "assignment", "resolution_state", "version_no"]),
        (IncidentResolution.__table__, ["confirmed_evidence", "root_cause_status"]),
        (AuditEvent.__table__, ["actor", "details_json"]),
    ]:
        assert {f"ck_{table.name}_{name}" for name in names} <= {
            item.name for item in table.constraints
        }


def test_query_indexes():
    index_columns = {
        table.name: {tuple(c.name for c in index.columns) for index in table.indexes}
        for table in TABLES
    }
    assert index_columns["incidents"] == {
        ("requester_id", "created_at"),
        ("status", "priority", "created_at"),
        ("assigned_team_id", "status"),
        ("resolution_due_at", "status"),
    }
    assert index_columns["incident_comments"] == {("incident_id", "created_at")}
    assert index_columns["incident_resolutions"] == {("incident_id", "resolved_at")}
    assert index_columns["audit_events"] == {
        ("incident_id", "occurred_at"),
        ("entity_type", "entity_id", "occurred_at"),
        ("correlation_id",),
    }
