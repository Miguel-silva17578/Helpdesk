from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "HelpDesk API"
    app_version: str = "0.1.0"
    environment: str = "development"
    database_url: str
    session_hours: int = Field(default=8, ge=1, le=168)
    # Cookies seguros só trafegam por HTTPS ou em localhost.
    cookie_secure: bool = True
    # Pasta com as telas já compiladas. Sem ela, a API roda sozinha.
    frontend_dist: Path | None = None

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
    )


settings = Settings()