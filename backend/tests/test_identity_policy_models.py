"""Inspect the initial ORM schema without connecting to a database."""

from sqlalchemy.dialects import mssql
from sqlalchemy.schema import CreateIndex, CreateTable

from app import models  # noqa: F401 (register mapped tables)
from app.db.base import Base


def test_initial_identity_policy_tables_registered() -> None:
    required = {
        "users",
        "support_teams",
        "policy_versions",
        "priority_rules",
        "routing_rules",
        "sla_targets",
    }
    assert required.issubset(Base.metadata.tables)


def test_sql_server_identity_and_utc_ddl() -> None:
    ddl = str(CreateTable(Base.metadata.tables["users"]).compile(dialect=mssql.dialect()))
    assert "BIGINT" in ddl
    assert "IDENTITY(1,1)" in ddl.replace(" ", "")
    assert "DATETIME2(3)" in ddl
    assert "SYSUTCDATETIME()" in ddl
    assert "uq_users_email" in ddl
    assert "ck_users_role" in ddl


def test_single_active_policy_filtered_index() -> None:
    policy = Base.metadata.tables["policy_versions"]
    index = next(i for i in policy.indexes if i.name == "ux_policy_versions_one_active")
    ddl = str(CreateIndex(index).compile(dialect=mssql.dialect()))
    assert index.unique
    assert "WHERE status = 'ACTIVE'" in ddl


def test_policy_foreign_keys() -> None:
    routing = Base.metadata.tables["routing_rules"]
    targets = {fk.target_fullname for fk in routing.foreign_keys}
    assert targets == {"policy_versions.policy_version_id", "support_teams.team_id"}
    for table in ("priority_rules", "sla_targets"):
        assert {fk.target_fullname for fk in Base.metadata.tables[table].foreign_keys} == {
            "policy_versions.policy_version_id"
        }
