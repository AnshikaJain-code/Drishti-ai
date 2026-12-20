from pathlib import Path
from typing import Literal

from pydantic import Field, PostgresDsn, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # AI provider credentials (optional)
    groq_api_key: SecretStr | None = None
    gemini_api_key: SecretStr | None = None

    # Configurable provider models
    groq_transcription_model: str = "whisper-large-v3-turbo"
    groq_observation_model: str = "llama-3.3-70b-versatile"
    gemini_vision_model: str = "gemini-2.5-flash"
    database_url: PostgresDsn
    jwt_secret_key: SecretStr | None = None
    jwt_algorithm: Literal["HS256", "HS384", "HS512"] = "HS256"
    access_token_expire_minutes: int = Field(default=30, ge=1, le=1440)
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
