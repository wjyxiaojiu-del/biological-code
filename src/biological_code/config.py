"""Application configuration for Horticulture Code."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Global settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # DeepSeek API
    deepseek_api_key: str = Field(default="", description="DeepSeek API key")
    deepseek_base_url: str = Field(
        default="https://api.deepseek.com",
        description="DeepSeek API base URL",
    )
    deepseek_model: str = Field(
        default="deepseek-chat",
        description="Default model name",
    )

    # NCBI API
    ncbi_api_key: str = Field(default="", description="NCBI API key")
    ncbi_email: str = Field(default="user@horticulture.code")

    # Application
    env: str = Field(default="development", alias="HORTICULTURE_ENV")
    log_level: str = Field(default="INFO")
    cors_origins: str = Field(default="*")

    # Storage
    data_dir: str = Field(default="./data")
    session_db_path: str = Field(default="./data/sessions.sqlite")


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
