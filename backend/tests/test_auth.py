"""Authentication and role regression tests using an injected in-memory identity store."""

import secrets
from datetime import UTC, datetime

import jwt
import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import get_identity_store
from app.core.config import Settings, get_settings
from app.core.security import hash_password
from app.core.tokens import ISSUER, audience, create_access_token
from app.main import app
from app.models import SupportTeam, User


class FakeIdentityStore:
    def __init__(self, password_hash: str) -> None:
        self.users = {
            user_id: User(
                user_id=user_id,
                email=f"{role.lower()}@example.invalid",
                display_name=role.title(),
                password_hash=password_hash,
                role=role,
                is_active=True,
            )
            for user_id, role in enumerate(("EMPLOYEE", "ANALYST", "MANAGER"), 1)
        }
        self.users[4] = User(
            user_id=4,
            email="inactive@example.invalid",
            display_name="Inactive",
            password_hash=password_hash,
            role="EMPLOYEE",
            is_active=False,
        )

    def by_email(self, email: str) -> User | None:
        return next((user for user in self.users.values() if user.email == email), None)

    def by_id(self, user_id: int) -> User | None:
        return self.users.get(user_id)

    def active_teams(self) -> list[SupportTeam]:
        return [SupportTeam(team_id=1, team_code="IAM", name="Identity", is_active=True)]


@pytest.fixture(scope="module")
def credentials():
    password = secrets.token_urlsafe(24)
    return password, hash_password(password)


@pytest.fixture
def auth_context(credentials):
    password, stored_hash = credentials
    store = FakeIdentityStore(stored_hash)
    settings = Settings(
        _env_file=None, serviceflow_env="test", auth_jwt_secret=secrets.token_urlsafe(48)
    )
    app.dependency_overrides[get_identity_store] = lambda: store
    app.dependency_overrides[get_settings] = lambda: settings
    try:
        with TestClient(app) as client:
            yield client, store, settings, password
    finally:
        app.dependency_overrides.clear()


def bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def login(client: TestClient, role: str, password: str):
    return client.post(
        "/api/v1/auth/login",
        json={"email": f" {role.upper()}@EXAMPLE.INVALID ", "password": password},
    )


@pytest.mark.parametrize("role", ["EMPLOYEE", "ANALYST", "MANAGER"])
def test_login_and_current_identity(auth_context, role):
    client, _, _, password = auth_context
    response = login(client, role, password)
    assert response.status_code == 200
    data = response.json()
    assert data["token_type"] == "bearer" and data["expires_in"] == 1800
    assert data["user"]["role"] == role
    assert "password_hash" not in data["user"]
    assert response.headers["Cache-Control"] == "no-store"
    me = client.get("/api/v1/auth/me", headers=bearer(data["access_token"]))
    assert me.status_code == 200
    assert me.json() == data["user"]


@pytest.mark.parametrize("role,expected", [("EMPLOYEE", 403), ("ANALYST", 200), ("MANAGER", 200)])
def test_support_team_role_boundary(auth_context, role, expected):
    client, _, _, password = auth_context
    token = login(client, role, password).json()["access_token"]
    response = client.get("/api/v1/support-teams", headers=bearer(token))
    assert response.status_code == expected
    if expected == 200:
        assert response.json() == [{"team_id": 1, "team_code": "IAM", "name": "Identity"}]
    else:
        assert response.json()["code"] == "FORBIDDEN"


@pytest.mark.parametrize("identity", ["employee", "unknown", "inactive"])
def test_invalid_credentials(auth_context, identity):
    client, _, _, password = auth_context
    supplied = secrets.token_urlsafe(24) if identity == "employee" else password
    response = login(client, identity, supplied)
    assert response.status_code == 401
    assert response.json()["code"] == "INVALID_CREDENTIALS"
    assert response.headers["WWW-Authenticate"] == "Bearer"
    assert supplied not in response.text


@pytest.mark.parametrize("header", [{}, {"Authorization": "Bearer invalid"}])
def test_missing_or_malformed_token(auth_context, header):
    client, _, _, _ = auth_context
    response = client.get("/api/v1/auth/me", headers=header)
    assert response.status_code == 401
    assert response.json()["code"] == "AUTH_REQUIRED"


@pytest.mark.parametrize(
    "defect",
    ["expired", "issuer", "audience", "missing_exp", "wrong_key", "algorithm", "subject", "future"],
)
def test_reject_invalid_token_claims(auth_context, defect):
    client, _, settings, _ = auth_context
    now = int(datetime.now(UTC).timestamp())
    claims = {
        "sub": "1",
        "iss": ISSUER,
        "aud": audience(settings),
        "iat": now,
        "nbf": now,
        "exp": now + 1800,
    }
    key = settings.auth_jwt_secret.get_secret_value()
    algorithm = "HS256"
    if defect == "expired":
        claims.update(iat=now - 1900, nbf=now - 1900, exp=now - 100)
    elif defect == "issuer":
        claims["iss"] = "different"
    elif defect == "audience":
        claims["aud"] = "serviceflow-api:development"
    elif defect == "missing_exp":
        claims.pop("exp")
    elif defect == "wrong_key":
        key = secrets.token_urlsafe(48)
    elif defect == "algorithm":
        algorithm = "HS384"
    elif defect == "subject":
        claims["sub"] = "invalid"
    elif defect == "future":
        claims.update(iat=now + 100, nbf=now + 100, exp=now + 1900)
    token = jwt.encode(claims, key, algorithm=algorithm)
    response = client.get("/api/v1/auth/me", headers=bearer(token))
    assert response.status_code == 401


def test_current_role_and_deactivation(auth_context):
    client, store, settings, _ = auth_context
    token = create_access_token(2, settings)
    assert client.get("/api/v1/support-teams", headers=bearer(token)).status_code == 200
    store.users[2].role = "EMPLOYEE"
    assert client.get("/api/v1/support-teams", headers=bearer(token)).status_code == 403
    store.users[2].is_active = False
    assert client.get("/api/v1/auth/me", headers=bearer(token)).status_code == 401


def test_unknown_token_subject(auth_context):
    client, _, settings, _ = auth_context
    token = create_access_token(999, settings)
    assert client.get("/api/v1/auth/me", headers=bearer(token)).status_code == 401


def test_validation_never_echoes_password(auth_context):
    client, _, _, _ = auth_context
    secret = secrets.token_urlsafe(150)
    response = client.post(
        "/api/v1/auth/login", json={"email": "employee@example.invalid", "password": secret}
    )
    assert response.status_code == 422
    assert secret not in response.text
    assert "input" not in response.json()["detail"][0]


def test_missing_signing_secret_fails_closed(auth_context):
    client, _, settings, password = auth_context
    app.dependency_overrides[get_settings] = lambda: settings.model_copy(
        update={"auth_jwt_secret": None}
    )
    response = login(client, "employee", password)
    assert response.status_code == 503
    assert response.json()["code"] == "CORE_UNAVAILABLE"
