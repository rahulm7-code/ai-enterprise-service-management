"""Verify concurrent incident updates using independent SQL Server sessions."""

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from uuid import uuid4

from sqlalchemy import delete, select, text
from sqlalchemy.orm import Session

from app.api.check_incidents import empty, get_users
from app.core.config import get_settings
from app.core.errors import ServiceError
from app.db.check_incident_schema import counts, verify_target
from app.db.seed_data import SLA_TARGETS
from app.db.session import create_db_engine
from app.models import AuditEvent, Incident
from app.schemas.incidents import IncidentCreate
from app.schemas.lifecycle import TriageCommand
from app.services.incidents import IncidentService
from app.services.lifecycle import LifecycleService


def main():
    settings = get_settings().model_copy(
        update={"serviceflow_env": "test"}
    )
    engine = create_db_engine(settings).execution_options(
        isolation_level="READ COMMITTED"
    )

    barrier = Barrier(2, timeout=15)
    subject = f"SYNTHETIC concurrency test {uuid4()}"
    incident_id = None

    class ConcurrentLifecycleService(LifecycleService):
        def _apply(self, user, incident, command, *args, **kwargs):
            assert incident.version_no == command.expected_version
            barrier.wait()

            return super()._apply(
                user, incident, command, *args, **kwargs
            )

    try:
        with Session(engine) as session:
            empty(session)
            users = get_users(session)

            original = IncidentService(session).create(
                users["E1"],
                IncidentCreate(
                    subject=subject,
                    description="Synthetic concurrent-update verification",
                    reported_impact="UNKNOWN",
                    reported_urgency="UNKNOWN",
                ),
            )

            incident_id = original.incident_id

        assert original.version_no == 1
        print("Committed synthetic test incident - PASS")

        commands = [
            TriageCommand(
                expected_version=1,
                category="NETWORK",
                verified_impact="HIGH",
                verified_urgency="HIGH",
            ),
            TriageCommand(
                expected_version=1,
                category="APPLICATION",
                verified_impact="LOW",
                verified_urgency="LOW",
            ),
        ]

        def worker(command):
            with Session(engine) as session:
                verify_target(session)
                session.execute(text("SET LOCK_TIMEOUT 15000"))
                spid = session.scalar(text("SELECT @@SPID"))

                try:
                    result = ConcurrentLifecycleService(session).triage(
                        users["A"], incident_id, command
                    )

                    return spid, 200, "SUCCESS", result

                except ServiceError as error:
                    session.rollback()

                    return spid, error.status_code, error.code, None

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(worker, commands))

        for spid, status, code, _ in results:
            print(f"SQL session {spid}: {status} {code}")

        assert len({result[0] for result in results}) == 2
        print("Independent SQL Server sessions - PASS")

        assert sorted(result[1] for result in results) == [200, 409]

        winner = next(result[3] for result in results if result[1] == 200)
        loser = next(result for result in results if result[1] == 409)

        assert loser[2] == "STALE_VERSION"
        print("Exactly one successful update and one conflict - PASS")

        with Session(engine) as session:
            verify_target(session)

            persisted = IncidentService(session).get(
                users["A"], incident_id
            )

            assert persisted.version_no == 2
            assert persisted.category == winner.category
            assert persisted.priority == winner.priority
            assert persisted.policy_version_id == original.policy_version_id

            assert persisted.resolution_due_at == (
                original.created_at
                + timedelta(hours=SLA_TARGETS[winner.priority])
            )

            print("Winning state, policy and SLA deadline preserved - PASS")

            events = session.execute(
                select(AuditEvent)
                .where(AuditEvent.incident_id == incident_id)
                .order_by(AuditEvent.audit_event_id)
            ).scalars().all()

            assert len(events) == 2
            assert [event.action for event in events] == [
                "CREATED",
                "TRIAGED",
            ]

            details = [json.loads(event.details_json) for event in events]

            assert details[0]["version_no"] == 1
            assert details[1]["version_no"] == 2
            assert details[1]["priority"] == winner.priority
            assert details[1]["previous_version"] == 1

            assert counts(session) == {
                "incidents": 1,
                "incident_comments": 0,
                "incident_resolutions": 0,
                "audit_events": 2,
            }

            print("No duplicate audit event or lost update - PASS")

    finally:
        try:
            if incident_id is not None:
                with engine.begin() as connection:
                    verify_target(connection)

                    stored_subject = connection.scalar(
                        select(Incident.subject).where(
                            Incident.incident_id == incident_id
                        )
                    )

                    if stored_subject != subject:
                        raise RuntimeError("Synthetic fixture identity mismatch")

                    connection.execute(
                        delete(AuditEvent).where(
                            AuditEvent.incident_id == incident_id
                        )
                    )

                    connection.execute(
                        delete(Incident).where(
                            Incident.incident_id == incident_id
                        )
                    )

                with engine.connect() as connection:
                    empty(connection)

                print("Synthetic fixture cleanup - PASS")
        finally:
            engine.dispose()

    print("Concurrent update and transaction integrity - PASS")


if __name__ == "__main__":
    main()