"""Unit tests for configuration."""

import os
import pytest

from biological_code.config import Settings, get_settings


class TestSettings:
    """Tests for Settings model."""

    def test_default_values(self) -> None:
        """Test that defaults are set correctly."""
        s = Settings()
        assert s.deepseek_base_url == "https://api.deepseek.com"
        assert s.deepseek_default_model == "deepseek-v4-pro"
        assert s.deepseek_flash_model == "deepseek-v4-flash"
        assert s.env == "development"
        assert s.log_level == "INFO"

    def test_from_env(self, monkeypatch) -> None:
        """Test loading from environment variables."""
        monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-test-key")
        monkeypatch.setenv("LOG_LEVEL", "DEBUG")

        # Clear cached settings
        get_settings.cache_clear()
        s = Settings()
        assert s.deepseek_api_key == "sk-test-key"
        assert s.log_level == "DEBUG"

    def test_data_dir_property(self, tmp_path) -> None:
        """Test data_dir creates directory."""
        s = Settings(chroma_db_path=str(tmp_path / "test" / "chroma"))
        data_dir = s.data_dir
        assert data_dir.exists()

    def test_get_settings_cached(self) -> None:
        """Test that get_settings returns cached instance."""
        get_settings.cache_clear()
        s1 = get_settings()
        s2 = get_settings()
        assert s1 is s2
