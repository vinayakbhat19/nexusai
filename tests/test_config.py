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


def test_production_refuses_default_secrets(monkeypatch):
    import pytest
    from pydantic import ValidationError

    monkeypatch.delenv("JWT_SECRET", raising=False)
    monkeypatch.delenv("ADMIN_API_KEY", raising=False)
    with pytest.raises((ValueError, ValidationError), match="production"):
        Settings(_env_file=None, environment="production")
    monkeypatch.undo()
    reset_settings()


def test_container_config_includes_migrations_and_secrets():
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    dockerfile_text = (root / "Dockerfile").read_text(encoding="utf-8")
    compose_text = (root / "docker-compose.yml").read_text(encoding="utf-8")

    assert "alembic.ini" in dockerfile_text
    assert "alembic/" in dockerfile_text
    assert "benchmark_results.json" in dockerfile_text
    assert "alembic upgrade head" in dockerfile_text
    assert "opencv-python-headless" in dockerfile_text
    assert "qdrant/qdrant:v1.13" in compose_text
    assert "JWT_SECRET" in compose_text


def test_default_gemini_model_is_3_1_flash_lite(monkeypatch):
    from pathlib import Path

    monkeypatch.delenv("DEFAULT_GEMINI_MODEL", raising=False)
    settings = Settings(_env_file=None)
    assert settings.default_gemini_model == "gemini-3.1-flash-lite"

    root = Path(__file__).resolve().parent.parent
    ocr_text = (root / "src" / "nexusai" / "ingestion" / "ocr.py").read_text(encoding="utf-8")
    compose_text = (root / "docker-compose.yml").read_text(encoding="utf-8")

    assert "gemini-1.5-flash" not in ocr_text
    assert "gemini-3.1-flash-lite" in ocr_text
    assert "gemini-3.1-flash-lite" in compose_text
    assert "ADMIN_API_KEY" in compose_text
