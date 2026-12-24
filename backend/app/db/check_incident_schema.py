"""Verify actual database constraints in rollback-only test transactions."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import func, insert, select, text
from sqlalchemy.exc import IntegrityError

from app.core.config import get_settings
from app.db.session import create_db_engine
from app.models import (
    AuditEvent,
    Incident,
    IncidentComment,
    IncidentResolution,
    PolicyVersion,
    User,
)

TABLES = [Incident, IncidentComment, IncidentResolution, AuditEvent]


def counts(connection):
    return {
        model.__tablename__: connection.scalar(select(func.count()).select_from(model.__table__))
        for model in TABLES
    }


def verify_target(connection):
    if connection.scalar(text("SELECT DB_NAME()")) != "ServiceFlowAI_Test":
        raise RuntimeError("This check may only run against ServiceFlowAI_Test")


def fixture(connection, **changes):
    requester = connection.execute(
        select(User.user_id).where(User.email == "employee1@example.invalid")
    ).scalar_one()
    policy = connection.execute(
        select(PolicyVersion.policy_version_id).where(PolicyVersion.status == "ACTIVE")
    ).scalar_one()
    now = datetime.now(UTC).replace(tzinfo=None)
    values = {
        "requester_id": requester,
        "policy_version_id": policy,
        "subject": "Synthetic VPN incident",
        "description": "Unable to access the test VPN",
        "reported_impact": "UNKNOWN",
        "reported_urgency": "UNKNOWN",
        "resolution_due_at": now + timedelta(hours=24),
        "created_at": now,
        "updated_at": now,
    }
    values.update(changes)
    incident = connection.execute(
        insert(Incident.__table__).values(**values).returning(Incident.incident_id)
    ).scalar_one()
    return incident, requester


def add_resolution(connection, incident, **changes):
    analyst = connection.execute(
        select(User.user_id).where(User.email == "analyst@example.invalid")
    ).scalar_one()
    values = {
        "incident_id": incident,
        "resolved_by": analyst,
        "summary": "Synthetic investigation completed",
        "root_cause_status": "UNCONFIRMED",
    }
    values.update(changes)
    connection.execute(insert(IncidentResolution.__table__).values(**values))


def add_audit(connection, incident, requester, **changes):
    values = {
        "incident_id": incident,
        "actor_type": "USER",
        "actor_user_id": requester,
        "entity_type": "INCIDENT",
        "entity_id": incident,
        "action": "CREATED",
        "correlation_id": uuid4(),
        "details_json": '{"synthetic":true}',
    }
    values.update(changes)
    connection.execute(insert(AuditEvent.__table__).values(**values))


def positive(connection):
    incident, requester = fixture(connection)
    row = connection.execute(
        select(Incident.status, Incident.priority, Incident.priority_review_required)
        .where(Incident.incident_id == incident)
    ).one()
    assert tuple(row) == ("NEW", "P3", True)
    connection.execute(
        insert(IncidentComment.__table__).values(
            incident_id=incident, author_id=requester, comment_kind="COMMENT",
            body="Synthetic clarification",
        )
    )
    # A persistence smoke check, not an authorized lifecycle transaction.
    add_resolution(connection, incident)
    add_audit(connection, incident, requester)
    assert all(n == 1 for n in counts(connection).values())


def missing_evidence(connection):
    incident, _ = fixture(connection)
    add_resolution(connection, incident, root_cause_status="CONFIRMED", root_cause="Hypothesis")


def invalid_actor(connection):
    incident, requester = fixture(connection)
    add_audit(connection, incident, requester, actor_user_id=None)


def invalid_json(connection):
    incident, requester = fixture(connection)
    add_audit(connection, incident, requester, details_json="not JSON")


def reject(engine, name, operation):
    with engine.connect() as connection:
        verify_target(connection)
        try:
            operation(connection)
        except IntegrityError as error:
            if name.casefold() not in str(error.orig).casefold():
                raise RuntimeError(f"Unexpected database error for {name}") from error
        else:
            raise RuntimeError(f"Database accepted invalid data: {name}")
        finally:
            connection.rollback()
    print(f"{name}: PASS (rejected)")


def main():
    settings = get_settings().model_copy(update={"serviceflow_env": "test"})
    engine = create_db_engine(settings)
    try:
        with engine.connect() as connection:
            verify_target(connection)
            before = counts(connection)
            if any(before.values()):
                raise RuntimeError("Expected empty incident test tables; no data was modified")
            try:
                positive(connection)
            finally:
                connection.rollback()
        print("Four-table insert and provisional defaults: PASS (rolled back)")
        for name, operation in [
            ("ck_incidents_subject", lambda c: fixture(c, subject="   ")),
            ("ck_incidents_assignment", lambda c: fixture(c, status="ASSIGNED")),
            ("fk_incidents_requester", lambda c: fixture(c, requester_id=-1)),
            ("ck_incident_resolutions_confirmed_evidence", missing_evidence),
            ("ck_audit_events_actor", invalid_actor),
            ("ck_audit_events_details_json", invalid_json),
        ]:
            reject(engine, name, operation)
        with engine.connect() as connection:
            verify_target(connection)
            after = counts(connection)
            assert after == before
        print(f"Unchanged incident table row counts: {after}")
        print("Incident persistence and rollback verification - PASS")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
