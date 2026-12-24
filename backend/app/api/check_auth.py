"""Interactive, live-SQL API smoke test; no credentials or tokens are printed."""

import secrets
from getpass import getpass

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app


def expect(status: int, expected: int, label: str) -> None:
    if status != expected:
        raise RuntimeError(f"{label}: expected HTTP {expected}, got {status}")
    print(f"{label}: HTTP {status} - PASS")


def main() -> None:
    if get_settings().serviceflow_env != "development":
        raise RuntimeError("Use the development environment and locally chosen demo credentials")
    with TestClient(app) as client:
        expect(client.get("/api/v1/auth/me").status_code, 401, "Missing credentials")
        expect(
            client.post(
                "/api/v1/auth/login",
                json={"email": "employee1@example.invalid", "password": secrets.token_urlsafe(24)},
            ).status_code,
            401,
            "Wrong password",
        )
        for email, role in (
            ("employee1@example.invalid", "EMPLOYEE"),
            ("analyst@example.invalid", "ANALYST"),
            ("manager@example.invalid", "MANAGER"),
        ):
            result = client.post(
                "/api/v1/auth/login",
                json={"email": email, "password": getpass(f"Password for {email}: ")},
            )
            expect(result.status_code, 200, f"{role} login")
            token = result.json()["access_token"]
            headers = {"Authorization": f"Bearer {token}"}
            me = client.get("/api/v1/auth/me", headers=headers)
            expect(me.status_code, 200, f"{role} identity")
            if me.json()["email"] != email or me.json()["role"] != role:
                raise RuntimeError("Active identity did not match the seeded account")
            teams = client.get("/api/v1/support-teams", headers=headers)
            expect(teams.status_code, 403 if role == "EMPLOYEE" else 200, f"{role} support teams")
            if role != "EMPLOYEE" and len(teams.json()) != 4:
                raise RuntimeError("Expected four active seeded support teams")
        print("Live SQL-backed authentication and role enforcement - PASS")


if __name__ == "__main__":
    main()
