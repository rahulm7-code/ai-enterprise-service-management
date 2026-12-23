"""Deterministic policy and credential tests; no live database required."""

import secrets

from app.core.security import hash_password, normalize_email, verify_password
from app.db.seed_data import PRIORITY_RULES, ROUTING_RULES, SLA_TARGETS, TEAMS, USERS


def test_priority_matrix_matches_business_requirements() -> None:
    levels = ("HIGH", "MEDIUM", "LOW")
    assert [
        [PRIORITY_RULES[(impact, urgency)] for urgency in levels] for impact in levels
    ] == [["P1", "P2", "P3"], ["P2", "P3", "P4"], ["P3", "P4", "P4"]]
    assert len(PRIORITY_RULES) == 9


def test_routing_rules_match_business_requirements() -> None:
    assert {category: TEAMS[code] for category, code in ROUTING_RULES.items()} == {
        "IDENTITY_ACCESS": "Identity & Access Support",
        "NETWORK": "Network Support",
        "APPLICATION": "Enterprise Applications",
        "OTHER": "Service Desk",
    }
    assert len(TEAMS) == len(ROUTING_RULES) == 4


def test_sla_elapsed_hours_match_business_requirements() -> None:
    assert SLA_TARGETS == {"P1": 4, "P2": 8, "P3": 24, "P4": 48}


def test_synthetic_accounts() -> None:
    assert len({email for email, _, _ in USERS}) == 4
    assert sorted(role for _, _, role in USERS) == ["ANALYST", "EMPLOYEE", "EMPLOYEE", "MANAGER"]
    assert all(email.endswith("@example.invalid") for email, _, _ in USERS)
    assert normalize_email(" Employee1@Example.Invalid ") == USERS[0][0]


def test_argon2_hash_round_trip() -> None:
    password = secrets.token_urlsafe(24)
    stored_hash = hash_password(password)
    assert stored_hash.startswith("$argon2id$")
    assert stored_hash != password
    assert verify_password(password, stored_hash)
    assert not verify_password(secrets.token_urlsafe(24), stored_hash)
