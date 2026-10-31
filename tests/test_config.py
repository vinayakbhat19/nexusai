"""Unit tests for configuration and settings management."""

from nexusai.config import Settings, get_settings, reset_settings


def test_settings_defaults():
    settings = get_settings()
    assert settings.app_name == "NexusAI"
    assert settings.vector_store_backend in ("qdrant", "in_memory")
    assert settings.similarity_top_k >= 1
    assert settings.chunk_size > settings.chunk_overlap
    assert ".pdf" in settings.supported_extensions


def test_settings_masked_dict():
    settings = Settings(
        openai_api_key="sk-proj-1234567890abcdef",
        gemini_api_key="AIzaSy1234567890abcdef",
    )
    masked = settings.masked_dict()
    assert masked["openai_api_key"] != "sk-proj-1234567890abcdef"
    assert masked["openai_api_key"].startswith("sk-")
    assert masked["openai_api_key"].endswith("def")
    assert masked["gemini_api_key"].startswith("AIz")


def test_settings_env_override(monkeypatch):
    monkeypatch.setenv("APP_NAME", "NexusOverride")
    monkeypatch.setenv("SIMILARITY_TOP_K", "12")
    reset_settings()
    settings = get_settings()
    assert settings.app_name == "NexusOverride"
    assert settings.similarity_top_k == 12
    reset_settings()
