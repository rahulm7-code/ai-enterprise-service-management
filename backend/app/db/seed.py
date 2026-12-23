"""Idempotent, transactional seed of V1 identities and immutable policy data."""

import argparse
import secrets
from datetime import UTC, datetime
from getpass import getpass

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import hash_password, normalize_email
from app.db.seed_data import (
    POLICY_DESCRIPTION,
    PRIORITY_RULES,
    ROUTING_RULES,
    SLA_TARGETS,
    TEAMS,
    USERS,
)
from app.db.session import create_db_engine
from app.models import PolicyVersion, PriorityRule, RoutingRule, SlaTarget, SupportTeam, User


def check_target(session: Session, settings: Settings) -> None:
    database = session.scalar(text("SELECT DB_NAME()"))
    schema = session.scalar(text("SELECT SCHEMA_NAME()"))
    if database != settings.database_name or schema != "dbo":
        raise RuntimeError(f"Unexpected seed target: {database}, schema {schema}")


def find_user(session: Session, email: str) -> User | None:
    return session.scalar(select(User).where(User.email == normalize_email(email)))


def collect_hashes(settings: Settings, missing: list[str]) -> dict[str, str]:
    """Collect credentials before entering the write transaction."""
    hashes = {}
    for email in missing:
        if settings.serviceflow_env == "test":
            # Test fixtures get unique random secrets, never printed or persisted in plaintext.
            password = secrets.token_urlsafe(24)
        else:
            password = getpass(f"Choose a unique demo password for {email} (12+ characters): ")
            if password != getpass("Confirm password: "):
                raise ValueError(f"Passwords did not match for {email}; no records were written")
        hashes[email] = hash_password(password)
    return hashes


def seed_users(session: Session, hashes: dict[str, str]) -> int:
    created = 0
    for email, display_name, role in USERS:
        user = find_user(session, email)
        if user is None:
            if email not in hashes:
                raise RuntimeError(f"User {email} changed during seed; retry")
            session.add(
                User(
                    email=normalize_email(email),
                    display_name=display_name,
                    password_hash=hashes[email],
                    role=role,
                    is_active=True,
                )
            )
            created += 1
        elif (
            user.email != normalize_email(email)
            or user.display_name != display_name
            or user.role != role
            or not user.is_active
            or not user.password_hash.startswith("$argon2id$")
        ):
            raise RuntimeError(f"Existing synthetic account differs: {email}; not overwritten")
    return created


def seed_teams(session: Session) -> tuple[dict[str, int], int]:
    ids = {}
    created = 0
    for code, name in TEAMS.items():
        team = session.scalar(select(SupportTeam).where(SupportTeam.team_code == code))
        if team is None:
            team = SupportTeam(team_code=code, name=name, is_active=True)
            session.add(team)
            session.flush()
            created += 1
        elif team.team_code != code or team.name != name or not team.is_active:
            raise RuntimeError(f"Existing team differs: {code}; not overwritten")
        ids[code] = team.team_id
    return ids, created


def verify_policy(session: Session, policy: PolicyVersion, team_ids: dict[str, int]) -> None:
    """Fail closed on existing policy drift; never amend a published version."""
    if (
        policy.status != "ACTIVE"
        or policy.published_at is None
        or policy.description != POLICY_DESCRIPTION
    ):
        raise RuntimeError("Policy V1 metadata differs from the initial baseline; not overwritten")

    policy_id = policy.policy_version_id
    priority = {
        (row.impact, row.urgency): row.priority
        for row in session.scalars(
            select(PriorityRule).where(PriorityRule.policy_version_id == policy_id)
        )
    }
    routes = {
        row.category: row.suggested_team_id
        for row in session.scalars(
            select(RoutingRule).where(RoutingRule.policy_version_id == policy_id)
        )
    }
    sla = {
        row.priority: row.resolution_hours
        for row in session.scalars(
            select(SlaTarget).where(SlaTarget.policy_version_id == policy_id)
        )
    }
    expected_routes = {category: team_ids[team] for category, team in ROUTING_RULES.items()}
    if priority != PRIORITY_RULES or routes != expected_routes or sla != SLA_TARGETS:
        raise RuntimeError("Published policy V1 rule data differs; not overwritten")


def seed_policy(session: Session, team_ids: dict[str, int]) -> int:
    policy = session.scalar(select(PolicyVersion).where(PolicyVersion.version_no == 1))
    if policy is not None:
        verify_policy(session, policy, team_ids)
        return 0

    if session.scalar(select(PolicyVersion.policy_version_id).where(
        PolicyVersion.status == "ACTIVE"
    )) is not None:
        raise RuntimeError("Another active policy exists; do not publish V1 over it")

    # Create as DRAFT, populate the complete rule set, and publish atomically.
    policy = PolicyVersion(version_no=1, status="DRAFT", description=POLICY_DESCRIPTION)
    session.add(policy)
    session.flush()
    policy_id = policy.policy_version_id

    session.add_all(
        PriorityRule(policy_version_id=policy_id, impact=impact, urgency=urgency, priority=priority)
        for (impact, urgency), priority in PRIORITY_RULES.items()
    )
    session.add_all(
        RoutingRule(
            policy_version_id=policy_id,
            category=category,
            suggested_team_id=team_ids[team],
        )
        for category, team in ROUTING_RULES.items()
    )
    session.add_all(
        SlaTarget(policy_version_id=policy_id, priority=priority, resolution_hours=hours)
        for priority, hours in SLA_TARGETS.items()
    )
    session.flush()
    policy.status = "ACTIVE"
    # DATETIME2 stores a timezone-free value; use UTC by convention.
    policy.published_at = datetime.now(UTC).replace(tzinfo=None)
    session.flush()
    verify_policy(session, policy, team_ids)

    return 1 + len(PRIORITY_RULES) + len(ROUTING_RULES) + len(SLA_TARGETS)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target", choices=("test", "development"), required=True)
    args = parser.parse_args()
    settings = get_settings().model_copy(update={"serviceflow_env": args.target})
    engine = create_db_engine(settings)
    try:
        with Session(engine) as session:
            check_target(session, settings)
            missing = [email for email, _, _ in USERS if find_user(session, email) is None]

        hashes = collect_hashes(settings, missing)
        with Session(engine) as session, session.begin():
            check_target(session, settings)
            users_created = seed_users(session, hashes)
            team_ids, teams_created = seed_teams(session)
            policy_rows_created = seed_policy(session, team_ids)

        total = users_created + teams_created + policy_rows_created
        print(f"Target: {settings.database_name}")
        print(
            f"Created: {users_created} users, {teams_created} teams, "
            f"{policy_rows_created} policy/rule rows; total {total}"
        )
        print("Verified: 4 synthetic users, 4 teams, 1 active policy, 9/4/4 rules")
        print("Seed committed - PASS (existing accounts and policies were not changed)")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
