"""Explicit-target migrations for the two local application databases."""

from logging.config import fileConfig

from sqlalchemy import text

from alembic import context
from app import models  # noqa: F401 (register mapped tables)
from app.core.config import get_settings
from app.db.base import Base
from app.db.session import create_db_engine

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_online() -> None:
    target = context.get_x_argument(as_dictionary=True).get("target")
    if target not in {"development", "test"}:
        raise RuntimeError("Select -x target=test or -x target=development explicitly")

    settings = get_settings().model_copy(update={"serviceflow_env": target})
    engine = create_db_engine(settings)
    try:
        with engine.connect() as connection:
            actual_database = connection.scalar(text("SELECT DB_NAME()"))
            actual_schema = connection.scalar(text("SELECT SCHEMA_NAME()"))
            if actual_database != settings.database_name or actual_schema != "dbo":
                raise RuntimeError(
                    f"Unexpected migration target: {actual_database}, schema {actual_schema}"
                )
            # Clear the read-only transaction before Alembic manages its own transaction.
            connection.rollback()
            context.configure(
                connection=connection,
                target_metadata=target_metadata,
                compare_type=True,
            )
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()


if context.is_offline_mode():
    raise RuntimeError("Use online mode so the database identity is verified before migration")
else:
    run_migrations_online()
