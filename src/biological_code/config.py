"""Application configuration using pydantic-settings."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Global application settings loaded from environment variables."""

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
    deepseek_default_model: str = Field(
        default="deepseek-v4-pro",
        description="Default model for complex tasks",
    )
    deepseek_flash_model: str = Field(
        default="deepseek-v4-flash",
        description="Fast/cheap model for simple queries",
    )

    # NCBI API (optional, raises rate limit from 3/s to 10/s)
    ncbi_api_key: str = Field(default="", description="NCBI API key for higher rate limits")
    ncbi_email: str = Field(default="user@biological.code", description="Email for NCBI E-utilities")

    # Application
    env: str = Field(default="development", alias="BIOLOGICAL_CODE_ENV")
    log_level: str = Field(default="INFO")

    # Memory & Storage
    chroma_db_path: str = Field(default="./data/chroma_db")
    user_profile_path: str = Field(default="./data/user_profile.json")
    session_db_path: str = Field(default="./data/sessions.sqlite")

    # Optional local model (for future)
    use_local_model: bool = Field(default=False)
    local_model_path: str | None = Field(default=None)

    @property
    def data_dir(self) -> Path:
        """Return the data directory path."""
        path = Path(self.chroma_db_path).parent
        path.mkdir(parents=True, exist_ok=True)
        return path


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
