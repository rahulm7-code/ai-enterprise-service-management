"""Offline command validation, policy contract and lifecycle guard tests."""

from datetime import datetime
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError

from app.core.errors import ServiceError
from app.schemas.auth import UserSummary
from app.schemas.lifecycle import (
    AssignmentCommand,
    ReopenCommand,
    ResolveCommand,
    TriageCommand,
    VersionedCommand,
)
from app.services.lifecycle import (
    LifecycleService,
    assignment_guard,
    redact_details,
    require_state,
    require_version,
)
from app.services.policy import evaluate_policy

TRIAGE = {
    "expected_version": 1, "category": "NETWORK",
    "verified_impact": "HIGH", "verified_urgency": "LOW",
}


@pytest.mark.parametrize("override", [
    {"expected_version": 0}, {"expected_version": "1"}, {"expected_version": True},
    {"verified_impact": "UNKNOWN"}, {"category": "INVALID"}, {"priority": "P1"},
])
def test_invalid_triage(override):
    with pytest.raises(ValidationError):
        TriageCommand.model_validate(TRIAGE | override)


@pytest.mark.parametrize("override", [
    {}, {"root_cause": "Cause"}, {"evidence": "Evidence"},
    {"root_cause": "  ", "evidence": "Evidence"},
    {"root_cause": "Cause", "evidence": "   "},
])
def test_confirmed_resolution_requires_cause_and_evidence(override):
    with pytest.raises(ValidationError):
        ResolveCommand.model_validate(
            {"expected_version": 1, "summary": "Fixed", "root_cause_status": "CONFIRMED"}
            | override
        )


def test_resolution_preserves_bounded_evidence():
    command = ResolveCommand(
        expected_version=1, summary=" Fixed ", root_cause_status="CONFIRMED",
        root_cause=" Cause ", evidence=" Evidence ",
    )
    assert (command.summary, command.root_cause, command.evidence) == ("Fixed", "Cause", "Evidence")


def test_unconfirmed_resolution_does_not_require_evidence():
    command = ResolveCommand(expected_version=1, summary="Fixed", root_cause_status="UNCONFIRMED")
    assert command.root_cause is None and command.evidence is None


@pytest.mark.parametrize("command,values", [
    (ReopenCommand, {"expected_version": 1}),
    (ReopenCommand, {"expected_version": 1, "reason": ""}),
    (AssignmentCommand, {"expected_version": 1, "team_id": 0}),
    (AssignmentCommand, {"expected_version": 1, "team_id": "1"}),
    (VersionedCommand, {"expected_version": 1, "status": "CLOSED"}),
])
def test_invalid_workflow_requests(command, values):
    with pytest.raises(ValidationError):
        command.model_validate(values)


@pytest.mark.parametrize("status", ["RESOLVED", "CLOSED"])
def test_inactive_states_cannot_assign(status):
    with pytest.raises(ServiceError) as error:
        assignment_guard(SimpleNamespace(status=status), 1, 1, None)
    assert error.value.code == "INVALID_TRANSITION"


def ticket(**changes):
    return SimpleNamespace(**({
        "incident_id": 1, "policy_version_id": 1, "version_no": 1, "status": "NEW",
        "updated_at": datetime(2026, 1, 1), "priority_review_required": False,
        "category": "NETWORK", "verified_impact": "HIGH", "verified_urgency": "LOW",
        "assigned_team_id": None,
    } | changes))


@pytest.mark.parametrize("state,team,suggested,reason,code", [
    ({"priority_review_required": True}, 1, 1, None, "TRIAGE_REQUIRED"),
    ({}, 2, 1, None, "REASON_REQUIRED"),
    ({"assigned_team_id": 1, "status": "ASSIGNED"}, 2, 2, None, "REASON_REQUIRED"),
    ({"assigned_team_id": 1, "status": "ASSIGNED"}, 1, 1, "TEAM_CAPACITY", "NO_CHANGE"),
])
def test_assignment_guards(state, team, suggested, reason, code):
    with pytest.raises(ServiceError) as error:
        assignment_guard(ticket(**state), team, suggested, reason)
    assert error.value.code == code


def test_routing_override_with_reason_allowed():
    assignment_guard(ticket(), 2, 1, "SPECIALIST_REQUIRED")


def test_stale_and_invalid_state_guards():
    with pytest.raises(ServiceError) as stale:
        require_version(ticket(version_no=2), 1)
    assert stale.value.code == "STALE_VERSION"
    with pytest.raises(ServiceError) as guard:
        require_state(ticket(status="CLOSED"), "RESOLVED")
    assert guard.value.code == "INVALID_TRANSITION"


def test_policy_queries_fail_closed_without_priority_rule():
    session = MagicMock()
    session.execute.return_value.one_or_none.return_value = None
    with pytest.raises(ServiceError) as error:
        evaluate_policy(session, 1, "NETWORK", "HIGH", "LOW")
    assert error.value.status_code == 503


def test_policy_queries_use_recorded_version_and_sql_result():
    session = MagicMock()
    session.execute.return_value.one_or_none.side_effect = [
        SimpleNamespace(priority="P4", resolution_hours=48),
        SimpleNamespace(suggested_team_id=7, is_active=False),
    ]
    decision = evaluate_policy(session, 11, "NETWORK", "LOW", "LOW")
    assert (decision.priority, decision.resolution_hours) == ("P4", 48)
    assert decision.routing.team_id == 7 and decision.routing.active is False
    for call in session.execute.call_args_list:
        assert 11 in call.args[0].compile().params.values()


def test_audit_redaction_rejects_arbitrary_strings_and_unknown_keys():
    detail = redact_details(
        '{"status":"ASSIGNED","priority":"password","assignment_reason":"TEAM_CAPACITY",'
        '"version_no":2,"body":"secret","assigned_team_id":"not an integer","actor":"secret"}'
    )
    assert detail == {"status": "ASSIGNED", "assignment_reason": "TEAM_CAPACITY", "version_no": 2}
    assert redact_details("malformed") == {}
    assert redact_details("[]") == {}


def test_atomic_write_rolls_back_if_audit_raises():
    session = MagicMock()
    session.execute.return_value.scalar_one_or_none.return_value = 2
    user = UserSummary(
        user_id=2, email="analyst@example.invalid", display_name="Analyst", role="ANALYST"
    )
    with (
        patch("app.services.lifecycle.record_audit", side_effect=SQLAlchemyError("synthetic")),
        pytest.raises(SQLAlchemyError),
    ):
        LifecycleService(session)._apply(
            user, ticket(status="ASSIGNED"), VersionedCommand(expected_version=1),
            "STARTED", {"status": "IN_PROGRESS"},
        )
    session.rollback.assert_called_once()
    session.commit.assert_not_called()
