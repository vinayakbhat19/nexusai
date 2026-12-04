"""Pytest configuration and fixtures."""

import os

import pytest

from nexusai.config import reset_settings

os.environ["LANGSMITH_TRACING"] = "false"
os.environ["LANGCHAIN_TRACING_V2"] = "false"
os.environ["VECTOR_STORE_BACKEND"] = "in_memory"
os.environ["DEFAULT_PROVIDER"] = "mock"
os.environ["EMBEDDING_PROVIDER"] = "mock"


@pytest.fixture(autouse=True)
def clean_settings():
    """Reset settings cache before and after every test."""
    reset_settings()
    yield
    reset_settings()
