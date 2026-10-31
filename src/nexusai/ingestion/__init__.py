"""Ingestion package for NexusAI."""

from __future__ import annotations

from nexusai.ingestion.loaders import (
    BaseLoader,
    CSVLoader,
    DocumentLoaderFactory,
    DocxLoader,
    IngestionError,
    PDFLoader,
    TextLoader,
)
from nexusai.ingestion.pipeline import IngestionPipeline

__all__ = [
    "BaseLoader",
    "TextLoader",
    "PDFLoader",
    "DocxLoader",
    "CSVLoader",
    "DocumentLoaderFactory",
    "IngestionPipeline",
    "IngestionError",
]
