"""Ingestion package for NexusAI."""

from __future__ import annotations

from nexusai.ingestion.detector import detect_document_type
from nexusai.ingestion.loaders import (
    AudioLoader,
    BaseLoader,
    CSVLoader,
    DocumentLoaderFactory,
    DocxLoader,
    ExcelLoader,
    ImageLoader,
    IngestionError,
    PDFLoader,
    TextLoader,
    ZipArchiveLoader,
)
from nexusai.ingestion.ocr import OCREngine, OCRResult
from nexusai.ingestion.pipeline import IngestionPipeline
from nexusai.ingestion.queue import IngestionJob, IngestionQueue

__all__ = [
    "BaseLoader",
    "TextLoader",
    "PDFLoader",
    "ImageLoader",
    "AudioLoader",
    "DocxLoader",
    "CSVLoader",
    "ExcelLoader",
    "ZipArchiveLoader",
    "DocumentLoaderFactory",
    "IngestionPipeline",
    "IngestionError",
    "OCREngine",
    "OCRResult",
    "IngestionQueue",
    "IngestionJob",
    "detect_document_type",
]
