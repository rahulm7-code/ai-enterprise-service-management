"""Negative SQL Server integrity tests: test database only, always rolled back."""

from collections.abc import Callable
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import IntegrityError

from app.core.config import get_settings
from app.db.seed_data import USERS
from app.db.session import create_db_engine

TABLES = (
    "users", "support_teams", "policy_versions", "priority_rules", "routing_rules", "sla_targets",
)
EXPECTED = {
    "users": 4,
    "support_teams": 4,
    "policy_versions": 1,
    "priority_rules": 9,
    "routing_rules": 4,
    "sla_targets": 4,
}


def require_test_database(connection: Connection) -> None:
    if connection.scalar(text("SELECT DB_NAME()")) != "ServiceFlowAI_Test":
        raise RuntimeError("Integrity tests may run only against ServiceFlowAI_Test")


def counts(engine: Engine) -> dict[str, int]:
    with engine.connect() as connection:
        require_test_database(connection)
        return {
            table: connection.scalar(text(f"SELECT COUNT_BIG(*) FROM dbo.{table}"))
            for table in TABLES
        }


def reject(engine: Engine, name: str, action: Callable[[Connection], None]) -> None:
    with engine.connect() as connection:
        require_test_database(connection)
        try:
            action(connection)
        except IntegrityError as exc:
            if name.casefold() not in str(exc.orig).casefold():
                raise RuntimeError(
                    f"Expected constraint {name} but a different error occurred"
                ) from exc
            print(f"{name}: PASS (rejected)")
        else:
            raise RuntimeError(f"{name}: FAILED (invalid insert accepted)")
        finally:
            # Also rolls back successful inserts if a guard unexpectedly fails.
            connection.rollback()


def invalid_role(connection: Connection) -> None:
    connection.execute(
        text(
            "INSERT dbo.users (email, display_name, password_hash, role, is_active) "
            "VALUES (:email, N'Negative test', N'not-a-real-hash', 'ADMIN', 1)"
        ),
        {"email": f"negative-{uuid4().hex}@example.invalid"},
    )


def duplicate_email(connection: Connection) -> None:
    connection.execute(
        text(
            "INSERT dbo.users (email, display_name, password_hash, role, is_active) "
            "SELECT email, display_name, password_hash, role, is_active "
            "FROM dbo.users WHERE email = :email"
        ),
        {"email": USERS[0][0]},
    )


def second_active_policy(connection: Connection) -> None:
    connection.execute(
        text(
            "INSERT dbo.policy_versions (version_no, status, published_at, description) "
            "SELECT MAX(version_no) + 1, 'ACTIVE', SYSUTCDATETIME(), N'Negative test' "
            "FROM dbo.policy_versions"
        )
    )


def orphan_priority_rule(connection: Connection) -> None:
    connection.execute(
        text(
            "INSERT dbo.priority_rules (policy_version_id, impact, urgency, priority) "
            "VALUES (-1, 'HIGH', 'HIGH', 'P1')"
        )
    )


def nonpositive_sla(connection: Connection) -> None:
    policy_id = connection.scalar(
        text(
            "INSERT dbo.policy_versions (version_no, status, published_at, description) "
            "OUTPUT INSERTED.policy_version_id "
            "SELECT MAX(version_no) + 1, 'DRAFT', NULL, N'Negative test' "
            "FROM dbo.policy_versions"
        )
    )
    connection.execute(
        text(
            "INSERT dbo.sla_targets (policy_version_id, priority, resolution_hours) "
            "VALUES (:policy_id, 'P1', 0)"
        ),
        {"policy_id": policy_id},
    )


def main() -> None:
    settings = get_settings().model_copy(update={"serviceflow_env": "test"})
    engine = create_db_engine(settings)
    try:
        before = counts(engine)
        if before != EXPECTED:
            raise RuntimeError(f"Expected only the initial test seed: {before}")
        for name, action in (
            ("ck_users_role", invalid_role),
            ("uq_users_email", duplicate_email),
            ("ux_policy_versions_one_active", second_active_policy),
            ("fk_priority_rules_policy_version", orphan_priority_rule),
            ("ck_sla_targets_resolution_hours", nonpositive_sla),
        ):
            reject(engine, name, action)
        after = counts(engine)
        if before != after:
            raise RuntimeError("Integrity test changed persistent row counts")
        print(f"Unchanged row counts: {after}")
        print("5 negative integrity tests and rollback verification - PASS")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
