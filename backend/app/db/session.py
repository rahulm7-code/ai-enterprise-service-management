"""SQL Server engine construction; no connection is opened at import time."""

from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.engine.url import URL

from app.core.config import Settings, get_settings


def database_url(settings: Settings) -> URL:
    """Build an ODBC URL using Windows integrated authentication."""
    if any(character in settings.sql_server for character in ";{}"):
        raise ValueError("Invalid SQL Server name")

    if (
        settings.sql_trust_server_certificate
        and settings.sql_server.casefold() != r".\sqlexpress"
    ):
        raise ValueError("Certificate trust exception is limited to local SQLEXPRESS")

    trust = "yes" if settings.sql_trust_server_certificate else "no"
    connection_string = (
        f"DRIVER={{{settings.sql_odbc_driver}}};"
        f"SERVER={settings.sql_server};"
        f"DATABASE={settings.database_name};"
        "Trusted_Connection=yes;"
        "Encrypt=yes;"
        f"TrustServerCertificate={trust};"
    )
    return URL.create("mssql+pyodbc", query={"odbc_connect": connection_string})


def create_db_engine(settings: Settings) -> Engine:
    """Construct a reusable engine with a five-second connection timeout."""
    return create_engine(
        database_url(settings),
        pool_pre_ping=True,
        hide_parameters=True,
        connect_args={"timeout": 5},
    )


@lru_cache(maxsize=1)
def get_engine() -> Engine:
    """Return the process-wide engine for the configured environment."""
    return create_db_engine(get_settings())
