"""Live test-DB API checks. Synthetic fixtures only; never touch development."""

import json
import secrets
from datetime import datetime, timedelta
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import insert, select, true, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ServiceError
from app.core.tokens import create_access_token
from app.db.check_incident_schema import counts, verify_target
from app.db.session import create_db_engine, get_db_session
from app.main import app
from app.models import AuditEvent, Incident, IncidentResolution, SupportTeam, User
from app.schemas.auth import UserSummary
from app.schemas.incidents import IncidentCreate
from app.services.incidents import IncidentService, utc_now

PATH = "/api/v1/incidents"
PAYLOAD = {
    "subject": "SYNTHETIC: VPN unavailable",
    "description": "SYNTHETIC: Unable to sign in",
    "reported_impact": "UNKNOWN",
    "reported_urgency": "LOW",
}


def check(response, expected, label):
    if response.status_code != expected:
        raise RuntimeError(f"{label}: expected HTTP {expected}, got {response.status_code}")
    print(f"{label}: HTTP {expected} - PASS")
    return response.json()


def empty(connection):
    verify_target(connection)
    observed = counts(connection)
    if any(observed.values()):
        raise RuntimeError("Expected empty test incident tables. No existing records were changed.")


def get_users(connection):
    users = {}
    for label, email in [
        ("E1", "employee1@example.invalid"),
        ("E2", "employee2@example.invalid"),
        ("A", "analyst@example.invalid"),
        ("M", "manager@example.invalid"),
    ]:
        row = connection.execute(
            select(User.user_id, User.email, User.display_name, User.role)
            .where(User.email == email, User.is_active == true())
        ).one()
        users[label] = UserSummary.model_validate(row._mapping)
    assert [users[k].role for k in users] == ["EMPLOYEE", "EMPLOYEE", "ANALYST", "MANAGER"]
    return users


def verify_http(client, connection, users, settings):
    # Use ephemeral test-audience tokens; current roles still come from live SQL.
    headers = {
        key: {"Authorization": "Bearer " + create_access_token(user.user_id, settings)}
        for key, user in users.items()
    }
    e1, e2, analyst, manager = (headers[key] for key in ("E1", "E2", "A", "M"))
    check(client.get(PATH), 401, "Unauthenticated list")
    for label, staff in [("Analyst", analyst), ("Manager", manager)]:
        check(client.post(PATH, headers=staff, json=PAYLOAD), 403, f"{label} cannot create")
    check(
        client.post(PATH, headers=e1, json=PAYLOAD | {"requester_id": users["E2"].user_id}),
        422, "Forged requester rejected",
    )
    check(
        client.post(PATH, headers=e1, json=PAYLOAD | {"priority": "P1"}),
        422, "Forged priority rejected",
    )
    assert all(n == 0 for n in counts(connection).values())
    first = check(client.post(PATH, headers=e1, json=PAYLOAD), 201, "Employee 1 intake")
    second = check(
        client.post(PATH, headers=e2, json=PAYLOAD | {"subject": "SYNTHETIC: Printer"}),
        201, "Employee 2 intake",
    )
    i1, i2 = first["incident_id"], second["incident_id"]
    assert i1 != i2
    assert first["requester_id"] == users["E1"].user_id
    assert first["incident_reference"] == f"INC-{i1:08d}"
    assert first["status"] == "NEW" and first["priority"] == "P3"
    assert first["priority_review_required"] and first["version_no"] == 1
    assert first["category"] is None and first["assigned_team_id"] is None
    created = datetime.fromisoformat(first["created_at"])
    due = datetime.fromisoformat(first["resolution_due_at"])
    assert created.utcoffset() == timedelta(0) and due - created == timedelta(hours=24)
    print("Provisional P3, policy deadline, reference and server identity - PASS")

    path1, path2 = f"{PATH}/{i1}", f"{PATH}/{i2}"
    own = check(client.get(PATH, headers=e1), 200, "Employee own queue")
    assert own["total"] == 1 and [item["incident_id"] for item in own["items"]] == [i1]
    own2 = check(client.get(PATH, headers=e2), 200, "Second employee own queue")
    assert own2["total"] == 1 and own2["items"][0]["incident_id"] == i2
    for label, staff in [("Analyst", analyst), ("Manager", manager)]:
        page = check(
            client.get(PATH, headers=staff, params={"status": "NEW", "limit": 1}),
            200, f"{label} shared queue",
        )
        assert page["total"] == 2 and len(page["items"]) == 1
        next_page = check(
            client.get(PATH, headers=staff, params={"status": "NEW", "limit": 1, "offset": 1}),
            200, f"{label} pagination",
        )
        assert next_page["items"][0]["incident_id"] != page["items"][0]["incident_id"]
    check(client.get(path1, headers=e1), 200, "Owner detail")
    check(client.get(path2, headers=e1), 404, "Other employee detail concealed")
    check(client.get(path2, headers=analyst), 200, "Analyst detail")
    check(client.get(path2, headers=manager), 200, "Manager detail")
    check(
        client.post(PATH, headers=e1, json=PAYLOAD | {"related_incident_id": i2}),
        404, "Other employee related incident concealed",
    )
    check(
        client.post(PATH, headers=e1, json=PAYLOAD | {"related_incident_id": i1}),
        409, "Related incident must be closed",
    )

    comment = {"body": "SYNTHETIC: Tried reconnecting", "expected_version": 1}
    check(client.post(path2 + "/comments", headers=e1, json=comment), 404, "Other ticket comment")
    result = check(
        client.post(path1 + "/comments", headers=e1, json=comment),
        201, "Owner clarification",
    )
    assert result["version_no"] == 2 and result["comment"]["author_id"] == users["E1"].user_id
    check(client.post(path1 + "/comments", headers=e1, json=comment), 409, "Stale version")
    reopen = comment | {"comment_kind": "REOPEN_REQUEST", "expected_version": 2}
    check(client.post(path1 + "/comments", headers=e1, json=reopen), 409, "NEW cannot reopen")
    check(
        client.post(path1 + "/comments", headers=analyst, json=reopen),
        403, "Staff reopen request",
    )
    result = check(
        client.post(path1 + "/comments", headers=analyst, json=comment | {"expected_version": 2}),
        201, "Shared support comment",
    )
    assert result["version_no"] == 3

    # Direct fixtures exercise status-dependent comment guards before workflow commands exist.
    team_id = connection.execute(
        select(SupportTeam.team_id).where(SupportTeam.team_code == "APPLICATIONS")
    ).scalar_one()
    now = utc_now()
    connection.execute(
        update(Incident.__table__).where(Incident.incident_id == i1).values(
            status="RESOLVED", category="APPLICATION", assigned_team_id=team_id,
            verified_impact="MEDIUM", verified_urgency="MEDIUM", priority_review_required=False,
            resolved_at=now, updated_at=now, version_no=4,
        )
    )
    connection.execute(insert(IncidentResolution.__table__).values(
        incident_id=i1, resolved_by=users["A"].user_id, summary="Synthetic resolution",
        root_cause_status="UNCONFIRMED", evidence="Internal synthetic investigation",
        resolved_at=now,
    ))
    result = check(
        client.post(path1 + "/comments", headers=e1, json=reopen | {"expected_version": 4}),
        201, "Requester reopen request",
    )
    assert result["version_no"] == 5
    detail = check(client.get(path1, headers=e1), 200, "Resolved detail")
    assert detail["status"] == "RESOLVED" and len(detail["comments"]) == 3
    assert len(detail["resolutions"]) == 1
    assert "evidence" not in detail["resolutions"][0]
    now = utc_now()
    connection.execute(
        update(Incident.__table__).where(Incident.incident_id == i1).values(
            status="CLOSED", closed_at=now, updated_at=now, version_no=6,
        )
    )
    check(
        client.post(path1 + "/comments", headers=e1, json=comment | {"expected_version": 6}),
        409, "Closed ticket is read-only",
    )
    recurrence = check(
        client.post(PATH, headers=e1, json=PAYLOAD | {"related_incident_id": i1}),
        201, "Own closed related incident",
    )
    assert recurrence["related_incident_id"] == i1
    filtered = check(
        client.get(PATH, headers=e1, params={"category": "APPLICATION", "team_id": team_id}),
        200, "Scoped category and team filters",
    )
    assert filtered["total"] == 1 and filtered["items"][0]["incident_id"] == i1

    # After successful commands only, audit events must match the business mutations.
    audits = connection.execute(select(AuditEvent.__table__)).mappings().all()
    assert len(audits) == 6
    assert sum(row["action"] == "CREATED" for row in audits) == 3
    assert sum(row["action"] == "COMMENT_ADDED" for row in audits) == 3
    assert len({row["correlation_id"] for row in audits}) == 6
    for row in audits:
        details = json.loads(row["details_json"])
        assert "body" not in details and "description" not in details and "subject" not in details
        assert "SYNTHETIC" not in row["details_json"]
        assert row["actor_user_id"] is not None
    assert counts(connection) == {
        "incidents": 3, "incident_comments": 3, "incident_resolutions": 1, "audit_events": 6,
    }
    print("Transactional creation/comment audit and rejected-operation counts - PASS")


def invalid_audit(session, user, incident_id, action, entity_type, entity_id, details, now):
    # Provoke a real SQL CHECK failure after the incident insert has been flushed.
    session.add(AuditEvent(
        occurred_at=now, actor_type="USER", actor_user_id=user.user_id,
        incident_id=incident_id, action=action, entity_type=entity_type, entity_id=entity_id,
        correlation_id=uuid4(), details_json="not JSON",
    ))
    try:
        session.flush()
    except IntegrityError as error:
        assert "ck_audit_events_details_json" in str(error.orig).casefold()
        raise
    raise RuntimeError("Expected audit JSON CHECK constraint rejection")


def atomicity(engine):
    with Session(engine) as session:
        verify_target(session)
        user = get_users(session)["E1"]
        with patch("app.services.incidents.record_audit", side_effect=invalid_audit) as failure:
            try:
                IncidentService(session).create(user, IncidentCreate.model_validate(PAYLOAD))
            except ServiceError as error:
                assert error.status_code == 503
            else:
                raise RuntimeError("Expected a real audit insert failure")
            failure.assert_called_once()
    with engine.connect() as connection:
        empty(connection)
    print("Failed SQL audit insert rolled back business insert - PASS")


def main():
    settings = get_settings().model_copy(update={
        "serviceflow_env": "test",
        "auth_jwt_secret": SecretStr(secrets.token_urlsafe(48)),
    })
    engine = create_db_engine(settings)
    previous = dict(app.dependency_overrides)
    try:
        with engine.connect() as connection:
            with connection.begin() as outer:
                empty(connection)
                users = get_users(connection)

                def test_session():
                    # Service commits never commit the enclosing test transaction.
                    with Session(bind=connection, join_transaction_mode="rollback_only") as session:
                        yield session

                app.dependency_overrides[get_settings] = lambda: settings
                app.dependency_overrides[get_db_session] = test_session
                with TestClient(app) as client:
                    verify_http(client, connection, users, settings)
                assert outer.is_active
                outer.rollback()
        with engine.connect() as connection:
            empty(connection)
        atomicity(engine)
        print("Live SQL-backed incident API, ownership, audit and rollback - PASS")
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)
        engine.dispose()


if __name__ == "__main__":
    main()
