"""Unit tests for document loaders and ingestion pipeline."""

import csv
from pathlib import Path

import docx
import pypdf
import pytest

from nexusai.ingestion import (
    CSVLoader,
    DocumentLoaderFactory,
    DocxLoader,
    IngestionError,
    IngestionPipeline,
    PDFLoader,
    TextLoader,
)
from nexusai.schemas import DocumentType


@pytest.fixture
def sample_txt_file(tmp_path: Path) -> Path:
    p = tmp_path / "sample.txt"
    p.write_text("This is a sample text file for NexusAI ingestion.", encoding="utf-8")
    return p


@pytest.fixture
def sample_md_file(tmp_path: Path) -> Path:
    p = tmp_path / "sample.md"
    p.write_text("# NexusAI Architecture\n\nModular RAG and Agentic platform.", encoding="utf-8")
    return p


@pytest.fixture
def sample_csv_file(tmp_path: Path) -> Path:
    p = tmp_path / "data.csv"
    with open(p, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "product", "sales"])
        writer.writerow(["1", "Widgets", "150"])
        writer.writerow(["2", "Gadgets", "230"])
    return p


@pytest.fixture
def sample_docx_file(tmp_path: Path) -> Path:
    p = tmp_path / "document.docx"
    doc = docx.Document()
    doc.add_heading("NexusAI Overview", level=1)
    doc.add_paragraph("NexusAI enables evidence-grounded research.")
    doc.save(str(p))
    return p


@pytest.fixture
def sample_pdf_file(tmp_path: Path) -> Path:
    p = tmp_path / "document.pdf"
    writer = pypdf.PdfWriter()
    writer.add_blank_page(width=72, height=72)
    with open(p, "wb") as f:
        writer.write(f)
    return p


def test_text_loader(sample_txt_file: Path):
    loader = TextLoader(sample_txt_file)
    docs = loader.load()
    assert len(docs) == 1
    assert "NexusAI ingestion" in docs[0].content
    assert docs[0].doc_type == DocumentType.TXT
    assert docs[0].metadata["filename"] == "sample.txt"


def test_markdown_loader(sample_md_file: Path):
    docs = DocumentLoaderFactory.load_file(sample_md_file)
    assert len(docs) == 1
    assert docs[0].doc_type == DocumentType.MD
    assert "# NexusAI Architecture" in docs[0].content


def test_csv_loader(sample_csv_file: Path):
    loader = CSVLoader(sample_csv_file)
    docs = loader.load()
    assert len(docs) == 1
    assert docs[0].doc_type == DocumentType.CSV
    assert "Columns: id, product, sales" in docs[0].content
    assert "Widgets" in docs[0].content
    assert docs[0].metadata["total_rows"] == 2


def test_docx_loader(sample_docx_file: Path):
    loader = DocxLoader(sample_docx_file)
    docs = loader.load()
    assert len(docs) == 1
    assert docs[0].doc_type == DocumentType.DOCX
    assert "NexusAI enables evidence-grounded research." in docs[0].content


def test_pdf_loader(sample_pdf_file: Path):
    loader = PDFLoader(sample_pdf_file)
    docs = loader.load()
    # Blank PDF produces 0 non-empty text docs
    assert isinstance(docs, list)


def test_loader_factory_unsupported_file(tmp_path: Path):
    p = tmp_path / "unsupported.xyz"
    p.write_text("random")
    with pytest.raises(ValueError, match="Unsupported file format"):
        DocumentLoaderFactory.get_loader(p)


def test_file_not_found():
    loader = TextLoader(Path("/non/existent/path/file.txt"))
    with pytest.raises(FileNotFoundError):
        loader.load()


def test_file_size_limit(tmp_path: Path, monkeypatch):
    p = tmp_path / "large.txt"
    p.write_bytes(b"x" * (2 * 1024 * 1024))  # 2 MB
    from nexusai.config import reset_settings

    monkeypatch.setenv("MAX_FILE_SIZE_MB", "1")
    reset_settings()

    loader = TextLoader(p)
    with pytest.raises(IngestionError, match="exceeds maximum allowed size"):
        loader.load()
    reset_settings()


def test_ingestion_pipeline_process_directory(tmp_path: Path, sample_txt_file: Path, sample_md_file: Path):
    pipeline = IngestionPipeline()
    docs, chunks = pipeline.process_directory(tmp_path)
    assert len(docs) >= 2
    assert len(chunks) >= 2
    assert any("sample.txt" in c.metadata["filename"] for c in chunks)
