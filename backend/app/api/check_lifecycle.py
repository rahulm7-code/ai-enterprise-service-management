"""Live rollback-only SQL Server lifecycle, routing and audit tests."""

import secrets
from datetime import datetime, timedelta
from unittest.mock import patch

from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.api.check_incidents import PATH, PAYLOAD, check, empty, get_users, invalid_audit
from app.core.config import get_settings
from app.core.errors import ServiceError
from app.core.tokens import create_access_token
from app.db.check_incident_schema import counts
from app.db.seed_data import PRIORITY_RULES, ROUTING_RULES, SLA_TARGETS
from app.db.session import create_db_engine, get_db_session
from app.main import app
from app.models import Incident, SupportTeam
from app.schemas.incidents import IncidentCreate
from app.schemas.lifecycle import TriageCommand
from app.services.incidents import IncidentService
from app.services.lifecycle import LifecycleService


def verify_workflow(client, connection, users, settings):
    headers = {
        key: {"Authorization": "Bearer " + create_access_token(user.user_id, settings)}
        for key, user in users.items()
    }
    employee, analyst, manager = (headers[key] for key in ("E1", "A", "M"))
    first = check(client.post(PATH, headers=employee, json=PAYLOAD), 201, "Intake")
    path = f"{PATH}/{first['incident_id']}"
    policy_id = first["policy_version_id"]
    created = datetime.fromisoformat(first["created_at"])
    ids = dict(connection.execute(select(SupportTeam.team_code, SupportTeam.team_id)).all())
    version = 1

    def command(name, header, expected, label, **fields):
        return check(
            client.post(path + "/" + name, headers=header,
                        json={"expected_version": version, **fields}),
            expected, label,
        )

    triage = {"category": "NETWORK", "verified_impact": "HIGH", "verified_urgency": "LOW"}
    command("triage", employee, 403, "Employee triage denied", **triage)
    command("triage", manager, 403, "Manager triage denied", **triage)
    command("start", analyst, 409, "Cannot start NEW")
    command("assignment", manager, 409, "Cannot assign unreviewed", team_id=ids["NETWORK"])
    check(client.get(path + "/audit", headers=employee), 403, "Employee audit denied")
    check(client.get(path + "/resolutions", headers=employee), 403, "Employee evidence denied")

    categories = tuple(ROUTING_RULES)
    for index, ((impact, urgency), priority) in enumerate(PRIORITY_RULES.items()):
        category = categories[index % len(categories)]
        result = command(
            "triage", analyst, 200, f"Policy {impact}/{urgency} -> {priority}",
            category=category, verified_impact=impact, verified_urgency=urgency,
        )
        version += 1
        assert result["version_no"] == version and result["status"] == "NEW"
        assert result["priority"] == priority and not result["priority_review_required"]
        assert result["assigned_team_id"] is None
        assert result["policy_version_id"] == policy_id
        assert result["category"] == category
        assert result["suggested_team_id"] == ids[ROUTING_RULES[category]]
        assert result["suggested_team_active"]
        assert datetime.fromisoformat(result["created_at"]) == created
        assert datetime.fromisoformat(result["resolution_due_at"]) == (
            created + timedelta(hours=SLA_TARGETS[priority])
        )
    suggested = result["suggested_team_id"]
    different = next(team for team in ids.values() if team != suggested)
    print("All nine SQL policy combinations and four category routes - PASS")
    check(
        client.post(path + "/triage", headers=analyst, json=triage | {
            "expected_version": version - 1,
        }),
        409, "Stale triage",
    )
    command("assignment", analyst, 409, "Override requires reason", team_id=different)
    connection.execute(
        update(SupportTeam.__table__).where(SupportTeam.team_id == different)
        .values(is_active=False)
    )
    command(
        "assignment", analyst, 409, "Inactive team denied",
        team_id=different, reason="SPECIALIST_REQUIRED",
    )
    connection.execute(
        update(SupportTeam.__table__).where(SupportTeam.team_id == different).values(is_active=True)
    )
    assigned = command(
        "assignment", analyst, 200, "Reasoned assignment override",
        team_id=different, reason="SPECIALIST_REQUIRED",
    )
    version += 1
    assert assigned["status"] == "ASSIGNED" and assigned["assigned_team_id"] == different
    assert assigned["version_no"] == version
    command("assignment", manager, 409, "Reassignment requires reason", team_id=suggested)
    reassigned = command(
        "assignment", manager, 200, "Manager reassignment",
        team_id=suggested, reason="CORRECT_MISROUTING",
    )
    version += 1
    assert reassigned["status"] == "ASSIGNED" and reassigned["assigned_team_id"] == suggested
    assert reassigned["version_no"] == version
    command("assignment", manager, 409, "Duplicate assignment denied", team_id=suggested)
    command("start", manager, 403, "Manager investigation denied")
    started = command("start", analyst, 200, "Analyst starts investigation")
    version += 1
    assert started["status"] == "IN_PROGRESS" and started["version_no"] == version

    # Re-triage an active ticket. It changes no assignment or workflow status.
    result = command("triage", analyst, 200, "Active ticket re-triage", **triage)
    version += 1
    assert result["version_no"] == version and result["status"] == "IN_PROGRESS"
    assert result["assigned_team_id"] == suggested and result["priority"] == "P3"
    assert result["policy_version_id"] == policy_id
    due = result["resolution_due_at"]
    assert datetime.fromisoformat(due) == created + timedelta(hours=24)
    command("close", manager, 409, "Unresolved close denied")
    command(
        "resolve", analyst, 422, "Confirmed cause without evidence denied",
        summary="SYNTHETIC: first attempt", root_cause_status="CONFIRMED",
    )
    resolved = command(
        "resolve", analyst, 200, "First resolution",
        summary="SYNTHETIC: service restored", root_cause_status="UNCONFIRMED",
        evidence="INTERNAL SYNTHETIC FIRST INVESTIGATION",
    )
    version += 1
    assert resolved["status"] == "RESOLVED" and resolved["version_no"] == version
    assert resolved["resolved_at"] is not None and len(resolved["resolutions"]) == 1
    first_res = resolved["resolutions"][0]["resolution_id"]
    assert "evidence" not in resolved["resolutions"][0]
    command("close", analyst, 403, "Analyst closure denied")
    command("reopen", analyst, 422, "Missing reopen reason denied")
    command("reopen", manager, 403, "Manager reopen denied", reason="ISSUE_RECURRED")
    reopened = command("reopen", analyst, 200, "Analyst reopens", reason="ISSUE_RECURRED")
    version += 1
    assert reopened["status"] == "IN_PROGRESS" and reopened["version_no"] == version
    assert reopened["resolved_at"] is None and reopened["resolution_due_at"] == due
    assert reopened["resolutions"][0]["resolution_id"] == first_res
    resolved = command(
        "resolve", analyst, 200, "Second resolution with evidence",
        summary="SYNTHETIC: permanent fix", root_cause_status="CONFIRMED",
        root_cause="INTERNAL SYNTHETIC CAUSE", evidence="INTERNAL SYNTHETIC EVIDENCE",
    )
    version += 1
    assert len(resolved["resolutions"]) == 2 and resolved["version_no"] == version
    assert resolved["resolutions"][0]["resolution_id"] == first_res
    assert resolved["resolutions"][1]["resolution_id"] != first_res
    closed = command("close", manager, 200, "Manager closes")
    version += 1
    assert closed["status"] == "CLOSED" and closed["version_no"] == version
    assert closed["closed_at"] is not None and closed["resolution_due_at"] == due
    command("reopen", analyst, 409, "CLOSED is terminal", reason="NEW_EVIDENCE")
    command("triage", analyst, 409, "Closed triage denied", **triage)
    command("assignment", manager, 409, "Closed assignment denied", team_id=different)

    public = check(client.get(path, headers=employee), 200, "Employee closed detail")
    assert len(public["resolutions"]) == 2 and public["status"] == "CLOSED"
    for resolution in public["resolutions"]:
        assert "root_cause" not in resolution and "evidence" not in resolution
    staff = check(
        client.get(path + "/resolutions", headers=analyst), 200, "Staff resolution evidence"
    )
    assert staff["total"] == 2 and staff["items"][1]["evidence"] == "INTERNAL SYNTHETIC EVIDENCE"
    audit = check(client.get(path + "/audit", headers=manager), 200, "Manager audit timeline")
    expected = (
        ["CREATED"] + ["TRIAGED"] * 9 + ["ASSIGNED", "REASSIGNED", "STARTED", "TRIAGED",
                                        "RESOLVED", "REOPENED", "RESOLVED", "CLOSED"]
    )
    assert audit["total"] == len(expected) == version == 18
    assert [event["action"] for event in audit["items"]] == expected
    assert [event["details"]["version_no"] for event in audit["items"]] == list(range(1, 19))
    assert len({event["correlation_id"] for event in audit["items"]}) == 18
    for event in audit["items"]:
        assert "SYNTHETIC" not in str(event["details"])
    assert audit["items"][10]["details"]["assignment_reason"] == "SPECIALIST_REQUIRED"
    assert audit["items"][11]["details"]["assignment_reason"] == "CORRECT_MISROUTING"
    page = check(
        client.get(path + "/audit", headers=analyst, params={"offset": 1, "limit": 1}),
        200, "Audit pagination",
    )
    assert page["total"] == 18 and page["items"][0] == audit["items"][1]
    assert counts(connection) == {
        "incidents": 1, "incident_comments": 0, "incident_resolutions": 2, "audit_events": 18,
    }
    print("Resolution history, protected evidence, audit and rejected-operation counts - PASS")


def verify_update_failure(engine):
    """Use a separate rollback-only fixture; real SQL CHECK failure after UPDATE."""
    with engine.connect() as connection:
        with connection.begin() as outer:
            empty(connection)
            users = get_users(connection)
            with Session(bind=connection, join_transaction_mode="rollback_only") as session:
                created = IncidentService(session).create(
                    users["E1"], IncidentCreate.model_validate(PAYLOAD)
                )

                def fail_after_update(
                    db, user, incident_id, action, entity_type, entity_id, details, now,
                ):
                    row = db.execute(
                        select(Incident.version_no, Incident.priority)
                        .where(Incident.incident_id == incident_id)
                    ).one()
                    assert tuple(row) == (2, "P1")
                    invalid_audit(
                        db, user, incident_id, action, entity_type, entity_id, details, now
                    )

                with patch(
                    "app.services.lifecycle.record_audit", side_effect=fail_after_update
                ) as failure:
                    try:
                        LifecycleService(session).triage(
                            users["A"], created.incident_id,
                            TriageCommand(
                                expected_version=1, category="NETWORK",
                                verified_impact="HIGH", verified_urgency="HIGH",
                            ),
                        )
                    except ServiceError as error:
                        assert error.status_code == 503
                    else:
                        raise RuntimeError("Expected the audit SQL CHECK failure")
                    failure.assert_called_once()
                assert not outer.is_active
    with engine.connect() as connection:
        empty(connection)
    print("Real SQL audit failure after workflow UPDATE rolled back test transaction - PASS")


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
                    with Session(bind=connection, join_transaction_mode="rollback_only") as session:
                        yield session

                app.dependency_overrides[get_settings] = lambda: settings
                app.dependency_overrides[get_db_session] = test_session
                with TestClient(app) as client:
                    verify_workflow(client, connection, users, settings)
                assert outer.is_active
                outer.rollback()
        with engine.connect() as connection:
            empty(connection)
            # Verify seed team state is unchanged after the temporary inactive-team fixture.
            assert all(connection.scalars(select(SupportTeam.is_active)))
        verify_update_failure(engine)
        print("Live SQL-backed lifecycle, policy, history and rollback - PASS")
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)
        engine.dispose()


if __name__ == "__main__":
    main()
