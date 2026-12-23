"""Deterministic tests; no SQL Server connection is required."""

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.db.session import database_url


@pytest.mark.parametrize(
    ("environment", "expected_database"),
    [("development", "ServiceFlowAI"), ("test", "ServiceFlowAI_Test")],
)
def test_database_target(environment: str, expected_database: str) -> None:
    settings = Settings(
        _env_file=None,
        serviceflow_env=environment,
        sql_server=r".\SQLEXPRESS",
        sql_odbc_driver="ODBC Driver 18 for SQL Server",
        sql_trust_server_certificate=True,
    )

    assert settings.database_name == expected_database
    url = database_url(settings)
    assert url.drivername == "mssql+pyodbc"
    connection_string = url.query["odbc_connect"]
    assert f"DATABASE={expected_database};" in connection_string
    assert "Trusted_Connection=yes;" in connection_string
    assert "Encrypt=yes;" in connection_string
    assert "TrustServerCertificate=yes;" in connection_string


def test_unknown_environment_rejected() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, serviceflow_env="production")


def test_remote_certificate_exception_rejected() -> None:
    settings = Settings(
        _env_file=None,
        sql_server="remote.example.invalid",
        sql_trust_server_certificate=True,
    )
    with pytest.raises(ValueError, match="limited to local"):
        database_url(settings)


def test_certificate_validation_when_exception_disabled() -> None:
    settings = Settings(
        _env_file=None,
        serviceflow_env="development",
        sql_server="remote.example.invalid",
        sql_trust_server_certificate=False,
        sql_odbc_driver="ODBC Driver 18 for SQL Server",
    )
    assert "TrustServerCertificate=no;" in database_url(settings).query["odbc_connect"]
