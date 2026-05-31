"""Tests for configuration settings."""

from pathlib import Path

from bookscout.config import get_settings


def test_settings_loads():
    """Test that settings can be loaded."""
    settings = get_settings()
    assert settings is not None


def test_settings_paths():
    """Test that default paths are set correctly."""
    settings = get_settings()
    assert settings.data_dir.name == "data"
    assert settings.logs_dir.name == "logs"
    assert isinstance(settings.project_root, Path)


def test_settings_model_defaults():
    """Test model settings have sensible defaults."""
    settings = get_settings()
    # Default model is a Qwen3-VL variant (HF "Qwen/..." or OpenRouter "qwen/..." slug).
    assert "qwen" in settings.model_id.lower()
    assert settings.max_new_tokens > 0
    assert 0 <= settings.temperature <= 1


def test_settings_match_thresholds():
    """Test matching settings are valid."""
    settings = get_settings()
    assert 0 <= settings.match_threshold <= 1
    assert settings.title_weight + settings.author_weight == 1.0


def test_settings_backend_default():
    """Default backend is openrouter for the hosted MVP."""
    settings = get_settings()
    assert settings.backend == "openrouter"
