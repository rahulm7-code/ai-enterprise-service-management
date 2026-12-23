"""Read-only verification of both dedicated databases."""

from sqlalchemy import text

from app.core.config import get_settings
from app.db.session import create_db_engine


def main() -> None:
    settings = get_settings()
    print(f"Configured environment: {settings.serviceflow_env}")

    for environment in ("development", "test"):
        target = settings.model_copy(update={"serviceflow_env": environment})
        engine = create_db_engine(target)
        try:
            with engine.connect() as connection:
                actual = connection.scalar(text("SELECT DB_NAME()"))
                if actual != target.database_name:
                    raise RuntimeError(
                        f"{environment}: expected {target.database_name}, got {actual}"
                    )
                print(f"{environment}: {actual} - PASS")
        finally:
            engine.dispose()


if __name__ == "__main__":
    main()
