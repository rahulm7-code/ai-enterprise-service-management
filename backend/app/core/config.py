"""Typed local application settings."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Only the two dedicated V1 database targets are supported."""

    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env",
        env_file_encoding="utf-8",
        extra="forbid",
    )

    serviceflow_env: Literal["development", "test"] = "development"
    sql_server: str = r".\SQLEXPRESS"
    sql_odbc_driver: Literal["ODBC Driver 18 for SQL Server"] = "ODBC Driver 18 for SQL Server"
    sql_trust_server_certificate: bool = False

    auth_jwt_secret: SecretStr | None = None

    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_chat_model: str = "qwen3:4b"
    ollama_embedding_model: str = "nomic-embed-text:v1.5"
    ollama_embedding_dimensions: int = 768

    @property
    def database_name(self) -> str:
        """Derive the database from the validated environment."""
        return "ServiceFlowAI_Test" if self.serviceflow_env == "test" else "ServiceFlowAI"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Load validated settings once per process."""
    return Settings()
