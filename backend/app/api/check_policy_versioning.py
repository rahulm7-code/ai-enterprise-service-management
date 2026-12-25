"""Verify policy version isolation using rollback-only SQL Server fixtures."""

from datetime import timedelta

from sqlalchemy import func, insert, select, update
from sqlalchemy.orm import Session

from app.api.check_incidents import empty, get_users
from app.core.config import get_settings
from app.core.errors import ServiceError
from app.db.check_incident_schema import counts
from app.db.seed_data import PRIORITY_RULES, ROUTING_RULES, SLA_TARGETS
from app.db.session import create_db_engine
from app.models import PolicyVersion, PriorityRule, RoutingRule, SlaTarget, SupportTeam
from app.schemas.incidents import IncidentCreate
from app.schemas.lifecycle import AssignmentCommand, TriageCommand
from app.services.incidents import IncidentService, utc_now
from app.services.lifecycle import LifecycleService
from app.services.policy import evaluate_policy


def policy_snapshot(connection):
    result = {}

    for model in (PolicyVersion, PriorityRule, RoutingRule, SlaTarget):
        table = model.__table__
        result[table.name] = connection.execute(
            select(table).order_by(*table.primary_key.columns)
        ).all()

    return result


def main():
    settings = get_settings().model_copy(
        update={"serviceflow_env": "test"}
    )
    engine = create_db_engine(settings)

    try:
        with engine.connect() as connection:
            with connection.begin() as outer:
                empty(connection)
                before = policy_snapshot(connection)
                users = get_users(connection)

                old_policy_id = connection.execute(
                    select(PolicyVersion.policy_version_id)
                    .where(PolicyVersion.status == "ACTIVE")
                ).scalar_one()

                next_version = connection.scalar(
                    select(func.max(PolicyVersion.version_no))
                ) + 1

                teams = dict(connection.execute(
                    select(SupportTeam.team_code, SupportTeam.team_id)
                ).all())

                new_policy_id = connection.execute(
                    insert(PolicyVersion.__table__).values(
                        version_no=next_version,
                        status="DRAFT",
                        description="Synthetic revised policy for verification",
                    ).returning(PolicyVersion.policy_version_id)
                ).scalar_one()

                revised_priorities = PRIORITY_RULES | {
                    ("HIGH", "HIGH"): "P2",
                }
                revised_routes = ROUTING_RULES | {
                    "NETWORK": "APPLICATIONS",
                }
                revised_slas = SLA_TARGETS | {
                    "P2": 6,
                    "P3": 12,
                }

                connection.execute(
                    insert(PriorityRule.__table__),
                    [
                        {
                            "policy_version_id": new_policy_id,
                            "impact": impact,
                            "urgency": urgency,
                            "priority": priority,
                        }
                        for (impact, urgency), priority
                        in revised_priorities.items()
                    ],
                )

                connection.execute(
                    insert(RoutingRule.__table__),
                    [
                        {
                            "policy_version_id": new_policy_id,
                            "category": category,
                            "suggested_team_id": teams[team],
                        }
                        for category, team in revised_routes.items()
                    ],
                )

                connection.execute(
                    insert(SlaTarget.__table__),
                    [
                        {
                            "policy_version_id": new_policy_id,
                            "priority": priority,
                            "resolution_hours": hours,
                        }
                        for priority, hours in revised_slas.items()
                    ],
                )

                with Session(
                    bind=connection,
                    join_transaction_mode="rollback_only",
                ) as session:
                    try:
                        evaluate_policy(
                            session, new_policy_id,
                            "NETWORK", "HIGH", "HIGH",
                        )
                    except ServiceError as error:
                        assert error.status_code == 503
                    else:
                        raise AssertionError("Draft policy was incorrectly used")

                    print("Draft policy excluded from evaluation - PASS")

                    original = IncidentService(session).create(
                        users["E1"],
                        IncidentCreate(
                            subject="SYNTHETIC: Before policy activation",
                            description="Synthetic historical policy test",
                            reported_impact="UNKNOWN",
                            reported_urgency="UNKNOWN",
                        ),
                    )

                    assert original.policy_version_id == old_policy_id
                    assert original.resolution_due_at == (
                        original.created_at + timedelta(hours=24)
                    )

                    print("Existing active policy used during intake - PASS")

                connection.execute(
                    update(PolicyVersion.__table__)
                    .where(PolicyVersion.policy_version_id == old_policy_id)
                    .values(status="RETIRED")
                )

                connection.execute(
                    update(PolicyVersion.__table__)
                    .where(PolicyVersion.policy_version_id == new_policy_id)
                    .values(status="ACTIVE", published_at=utc_now())
                )

                assert connection.scalar(
                    select(func.count()).select_from(PolicyVersion)
                    .where(PolicyVersion.status == "ACTIVE")
                ) == 1

                print("Synthetic revised policy activated - PASS")

                with Session(
                    bind=connection,
                    join_transaction_mode="rollback_only",
                ) as session:
                    intake = IncidentService(session)
                    lifecycle = LifecycleService(session)

                    newer = intake.create(
                        users["E2"],
                        IncidentCreate(
                            subject="SYNTHETIC: After policy activation",
                            description="Synthetic new policy test",
                            reported_impact="UNKNOWN",
                            reported_urgency="UNKNOWN",
                        ),
                    )

                    assert newer.policy_version_id == new_policy_id
                    assert newer.resolution_due_at == (
                        newer.created_at + timedelta(hours=12)
                    )

                    print("New incident uses revised provisional SLA - PASS")

                    command = TriageCommand(
                        expected_version=1,
                        category="NETWORK",
                        verified_impact="HIGH",
                        verified_urgency="HIGH",
                    )

                    old_result = lifecycle.triage(
                        users["A"], original.incident_id, command
                    )

                    new_result = lifecycle.triage(
                        users["A"], newer.incident_id, command
                    )

                    assert old_result.policy_version_id == old_policy_id
                    assert old_result.priority == "P1"
                    assert old_result.resolution_due_at == (
                        original.created_at + timedelta(hours=4)
                    )
                    assert old_result.suggested_team_id == teams["NETWORK"]

                    print("Older incident retains original policy - PASS")

                    assert new_result.policy_version_id == new_policy_id
                    assert new_result.priority == "P2"
                    assert new_result.resolution_due_at == (
                        newer.created_at + timedelta(hours=6)
                    )
                    assert new_result.suggested_team_id == teams["APPLICATIONS"]

                    print("New incident uses revised rules and routing - PASS")

                    for result in (old_result, new_result):
                        assigned = lifecycle.assign(
                            users["A"],
                            result.incident_id,
                            AssignmentCommand(
                                expected_version=2,
                                team_id=result.suggested_team_id,
                            ),
                        )

                        assert assigned.assigned_team_id == result.suggested_team_id
                        assert assigned.policy_version_id == result.policy_version_id
                        assert assigned.version_no == 3

                        audit = lifecycle.audits(
                            users["M"], result.incident_id, 0, 100
                        )

                        assert audit.total == 3
                        assert [item.action for item in audit.items] == [
                            "CREATED", "TRIAGED", "ASSIGNED",
                        ]

                        assert all(
                            item.details["policy_version_id"]
                            == result.policy_version_id
                            for item in audit.items
                        )

                    print("Version-specific assignment and audit - PASS")

                assert counts(connection) == {
                    "incidents": 2,
                    "incident_comments": 0,
                    "incident_resolutions": 0,
                    "audit_events": 6,
                }

                assert outer.is_active
                outer.rollback()

        with engine.connect() as connection:
            empty(connection)
            assert policy_snapshot(connection) == before

        print("Original policy records restored without modification - PASS")
        print("Policy version isolation and historical integrity - PASS")

    finally:
        engine.dispose()


if __name__ == "__main__":
    main()