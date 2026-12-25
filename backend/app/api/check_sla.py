"""Live SQL Server test-only SLA fixtures, frozen UTC clock and rollback checks."""

import secrets
from datetime import datetime, timedelta

from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import insert, select
from sqlalchemy.orm import Session

from app.api.check_incidents import check, empty, get_users
from app.api.v1.sla import get_sla_as_of
from app.core.config import get_settings
from app.core.tokens import create_access_token
from app.db.check_incident_schema import counts
from app.db.seed_data import SLA_TARGETS
from app.db.session import create_db_engine, get_db_session
from app.main import app
from app.models import Incident, PolicyVersion, SupportTeam

PATH = "/api/v1/sla"
NOW = datetime(2026, 12, 24, 18)
HOUR = timedelta(hours=1)
MS = timedelta(milliseconds=1)


def create_fixtures(connection, users):
    policy = connection.execute(
        select(PolicyVersion.policy_version_id).where(PolicyVersion.status == "ACTIVE")
    ).scalar_one()
    team = connection.execute(
        select(SupportTeam.team_id).where(SupportTeam.team_code == "NETWORK")
    ).scalar_one()
    # Direct synthetic rows isolate monitoring from workflow mutations. The lifecycle
    # and policy-writing API were exercised separately in check_lifecycle.
    cases = [
        ("PROVISIONAL", "E1", "NEW", "P3", NOW + HOUR, None, None, True),
        ("PROVISIONAL", "E2", "NEW", "P3", NOW - MS, None, None, True),
        ("ON_TRACK", "E1", "NEW", "P3", NOW + HOUR + MS, None, None, False),
        ("APPROACHING", "E1", "ASSIGNED", "P1", NOW + HOUR, None, None, False),
        ("APPROACHING", "E2", "NEW", "P3", NOW, None, None, False),
        ("BREACHED", "E2", "IN_PROGRESS", "P2", NOW - MS, None, None, False),
        ("MET", "E1", "CLOSED", "P3", NOW - HOUR, NOW - HOUR, NOW, False),
        ("MISSED", "E2", "RESOLVED", "P3", NOW - HOUR, NOW - HOUR + MS, None, False),
    ]
    verified = {"P1": ("HIGH", "HIGH"), "P2": ("HIGH", "MEDIUM"), "P3": ("MEDIUM", "MEDIUM")}
    fixtures = {}
    for state, owner, status, priority, due, resolved, closed, review in cases:
        created = due - timedelta(hours=SLA_TARGETS[priority])
        impact, urgency = verified[priority] if not review else (None, None)
        incident_id = connection.execute(
            insert(Incident.__table__).values(
                requester_id=users[owner].user_id,
                subject=f"SYNTHETIC: SLA {state}",
                description="SYNTHETIC: read-only monitoring fixture",
                status=status, category=None if review else "NETWORK",
                assigned_team_id=None if status == "NEW" else team,
                reported_impact="UNKNOWN", reported_urgency="UNKNOWN",
                verified_impact=impact, verified_urgency=urgency,
                priority=priority, priority_review_required=review,
                policy_version_id=policy, resolution_due_at=due,
                resolved_at=resolved, closed_at=closed,
                created_at=created, updated_at=closed or resolved or created,
            ).returning(Incident.incident_id)
        ).scalar_one()
        fixtures[incident_id] = (state, owner, priority, due, resolved, review)
    return fixtures, team


def verify_monitoring(client, connection, users, settings):
    headers = {
        key: {"Authorization": "Bearer " + create_access_token(user.user_id, settings)}
        for key, user in users.items()
    }
    employee, analyst, manager = (headers[key] for key in ("E1", "A", "M"))
    queue, summary = PATH + "/incidents", PATH + "/summary"
    check(client.get(queue), 401, "Unauthenticated SLA queue")
    check(client.get(queue, headers=employee), 403, "Employee SLA queue denied")
    check(client.get(summary, headers=employee), 403, "Employee SLA summary denied")
    empty_result = check(client.get(summary, headers=analyst), 200, "Empty SLA summary")
    assert empty_result["total"] == 0 and empty_result["resolution_met_rate_pct"] is None
    assert all(value == 0 for value in empty_result["counts"].values())

    fixtures, team = create_fixtures(connection, users)
    before_counts = counts(connection)
    before_rows = connection.execute(
        select(Incident.__table__).order_by(Incident.incident_id)
    ).all()
    expected_counts = {
        state: sum(value[0] == state for value in fixtures.values())
        for state in ("PROVISIONAL", "ON_TRACK", "APPROACHING", "BREACHED", "MET", "MISSED")
    }
    for incident_id, (state, owner, _, due, resolved, review) in fixtures.items():
        path = f"{queue}/{incident_id}"
        result = check(client.get(path, headers=headers[owner]), 200, f"Owner detail {state}")
        other = "E2" if owner == "E1" else "E1"
        check(client.get(path, headers=headers[other]), 404, "Foreign SLA detail concealed")
        assert result["sla_state"] == state
        assert result["provisional_overdue"] == (review and NOW > due)
        assert result["deadline_delta_seconds"] == round(
            (due - (resolved or NOW)).total_seconds(), 3
        )
        timestamp = datetime.fromisoformat(result["as_of"])
        assert timestamp.utcoffset() == timedelta(0) and timestamp.replace(tzinfo=None) == NOW
        assert "description" not in result and "evidence" not in result

    for state, count in expected_counts.items():
        page = check(
            client.get(queue, headers=analyst, params={"sla_state": state}),
            200, f"SQL state filter {state}",
        )
        assert page["total"] == count
        assert {item["incident_id"] for item in page["items"]} == {
            incident_id for incident_id, value in fixtures.items() if value[0] == state
        }
        assert all(item["sla_state"] == state for item in page["items"])

    page = check(client.get(queue, headers=manager), 200, "Manager SLA queue")
    sorted_ids = sorted(fixtures, key=lambda i: (fixtures[i][3], i))
    assert [item["incident_id"] for item in page["items"]] == sorted_ids
    page = check(
        client.get(queue, headers=analyst, params={"offset": 2, "limit": 2}),
        200, "Deterministic SLA pagination",
    )
    assert page["total"] == len(fixtures)
    assert [item["incident_id"] for item in page["items"]] == sorted_ids[2:4]
    page = check(
        client.get(queue, headers=analyst, params={"priority": "P1", "team_id": team}),
        200, "Priority and team filter",
    )
    assert page["total"] == 1 and page["items"][0]["priority"] == "P1"
    check(
        client.get(queue, headers=analyst, params={"sla_state": "INVALID"}),
        422, "Invalid SLA state",
    )
    check(client.get(queue, headers=analyst, params={"limit": 101}), 422, "Page bound")

    result = check(client.get(summary, headers=manager), 200, "SQL SLA summary")
    assert result["counts"] == expected_counts and result["total"] == len(fixtures)
    assert result["provisional_overdue"] == 1 and result["official_completed"] == 2
    assert result["resolution_met_rate_pct"] == 50.0
    result = check(
        client.get(summary, headers=analyst, params={"priority": "P1", "team_id": team}),
        200, "Filtered SLA summary",
    )
    assert result["total"] == 1 and result["counts"]["APPROACHING"] == 1
    assert result["resolution_met_rate_pct"] is None
    assert counts(connection) == before_counts
    assert connection.execute(
        select(Incident.__table__).order_by(Incident.incident_id)
    ).all() == before_rows
    print("SLA boundaries, RBAC, SQL filtering, summary and no mutation - PASS")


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
                app.dependency_overrides[get_sla_as_of] = lambda: NOW
                with TestClient(app) as client:
                    verify_monitoring(client, connection, users, settings)
                assert outer.is_active
                outer.rollback()
        with engine.connect() as connection:
            empty(connection)
        print("Live SQL-backed SLA monitoring and rollback - PASS")
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)
        engine.dispose()


if __name__ == "__main__":
    main()
