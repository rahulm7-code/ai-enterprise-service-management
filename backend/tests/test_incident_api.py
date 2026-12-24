"""Offline schema, service guard and SQL query contract tests.

The separate check_incidents command exercises the real SQL Server transactions.
"""

from unittest.mock import MagicMock

import pytest
from pydantic import ValidationError
from sqlalchemy.dialects import mssql

from app.core.errors import ServiceError
from app.schemas.auth import UserSummary
from app.schemas.incidents import CommentCreate, IncidentCreate
from app.services.incidents import IncidentService, visible_incidents

VALID = {
    "subject": " VPN unavailable ",
    "description": " Employee reports an error ",
    "reported_impact": "UNKNOWN",
    "reported_urgency": "LOW",
}


def actor(role="EMPLOYEE"):
    return UserSummary(
        user_id=5, role=role, email="synthetic@example.invalid", display_name="Synthetic"
    )


def test_intake_trims_text():
    command = IncidentCreate.model_validate(VALID)
    assert command.subject == "VPN unavailable"
    assert command.description == "Employee reports an error"


@pytest.mark.parametrize(
    "override",
    [
        {"subject": "  \t  "},
        {"subject": "x" * 201},
        {"subject": "\U0001f680" * 101},
        {"description": "bad\x00text"},
        {"reported_impact": "CRITICAL"},
        {"requester_id": 999},
        {"priority": "P1"},
        {"status": "RESOLVED"},
        {"related_incident_id": "1"},
    ],
)
def test_invalid_intake(override):
    with pytest.raises(ValidationError):
        IncidentCreate.model_validate(VALID | override)


@pytest.mark.parametrize(
    "override",
    [
        {"body": " \t "},
        {"expected_version": 0},
        {"expected_version": True},
        {"expected_version": "1"},
        {"author_id": 999},
        {"comment_kind": "INTERNAL"},
    ],
)
def test_invalid_comment(override):
    with pytest.raises(ValidationError):
        CommentCreate.model_validate({"body": "clarification", "expected_version": 1} | override)


def test_employee_scope_is_in_sql_not_post_filtering():
    statement = visible_incidents(actor())
    compiled = statement.compile(dialect=mssql.dialect())
    assert "WHERE incidents.requester_id =" in str(compiled)
    assert 5 in compiled.params.values()


@pytest.mark.parametrize("role", ["ANALYST", "MANAGER"])
def test_support_staff_share_queue_but_cannot_create(role):
    assert "WHERE" not in str(visible_incidents(actor(role)))
    session = MagicMock()
    with pytest.raises(ServiceError) as exc:
        IncidentService(session).create(actor(role), IncidentCreate.model_validate(VALID))
    assert exc.value.status_code == 403
    session.add.assert_not_called()


def test_missing_or_inaccessible_incident_returns_same_404():
    session = MagicMock()
    session.scalar.return_value = None
    with pytest.raises(ServiceError) as exc:
        IncidentService(session).get(actor(), 12345)
    assert exc.value.status_code == 404
    assert exc.value.code == "NOT_FOUND"


def test_no_active_sla_target_fails_closed():
    session = MagicMock()
    session.execute.return_value.one_or_none.return_value = None
    with pytest.raises(ServiceError) as exc:
        IncidentService(session).create(actor(), IncidentCreate.model_validate(VALID))
    assert exc.value.status_code == 503
    session.add.assert_not_called()
    session.commit.assert_not_called()


@pytest.mark.parametrize(
    "status,version,kind,role,expected",
    [
        ("NEW", 2, "COMMENT", "EMPLOYEE", "STALE_VERSION"),
        ("CLOSED", 1, "COMMENT", "EMPLOYEE", "INVALID_TRANSITION"),
        ("NEW", 1, "REOPEN_REQUEST", "EMPLOYEE", "INVALID_TRANSITION"),
        ("RESOLVED", 1, "REOPEN_REQUEST", "ANALYST", "FORBIDDEN"),
    ],
)
def test_comment_guards_before_mutation(status, version, kind, role, expected):
    session = MagicMock()
    incident = session.scalar.return_value
    incident.status = status
    incident.version_no = version
    command = CommentCreate(body="clarification", expected_version=1, comment_kind=kind)
    with pytest.raises(ServiceError) as exc:
        IncidentService(session).add_comment(actor(role), 1, command)
    assert exc.value.code == expected
    session.execute.assert_not_called()
    session.add.assert_not_called()
    session.commit.assert_not_called()
