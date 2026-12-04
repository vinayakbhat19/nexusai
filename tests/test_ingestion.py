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


def test_scanned_pdf_produces_chunks(tmp_path: Path, monkeypatch):
    """When ENABLE_PDF_OCR is enabled, a scanned PDF without native text must yield chunks via OCR."""
    from PIL import Image, ImageDraw
    from nexusai.config import reset_settings

    monkeypatch.setenv("ENABLE_PDF_OCR", "true")
    reset_settings()

    # Create synthetic scanned image and save as image-only PDF
    img = Image.new("RGB", (600, 200), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.text((20, 50), "Campus Placement Statistics 2026", fill=(0, 0, 0))

    scanned_pdf_path = tmp_path / "scanned_placement_report.pdf"
    img.save(str(scanned_pdf_path), format="PDF")

    try:
        pipeline = IngestionPipeline()
        docs, chunks = pipeline.process_file(scanned_pdf_path)

        assert len(docs) > 0, "Scanned PDF without text layer produced 0 documents"
        assert len(chunks) > 0, "Scanned PDF produced 0 chunks"
    finally:
        monkeypatch.undo()
        reset_settings()


def test_content_based_file_detection(tmp_path: Path):
    """File format must be detected from magic bytes, not file extension."""
    from PIL import Image

    from nexusai.ingestion.detector import detect_document_type

    # Disguised PDF with .txt extension
    pdf_disguised = tmp_path / "fake.txt"
    pdf_disguised.write_bytes(b"%PDF-1.7\n%fake content\n")
    assert detect_document_type(pdf_disguised) == DocumentType.PDF

    # Disguised PNG with .dat extension
    png_disguised = tmp_path / "fake.dat"
    img = Image.new("RGB", (50, 50), color=(200, 200, 200))
    img.save(str(png_disguised), format="PNG")
    assert detect_document_type(png_disguised) == DocumentType.IMAGE

    # CSV file
    csv_file = tmp_path / "data.csv"
    csv_file.write_text("a,b,c\n1,2,3\n4,5,6\n", encoding="utf-8")
    assert detect_document_type(csv_file) == DocumentType.CSV


def test_image_loader_extracts_text(tmp_path: Path):
    """ImageLoader must extract text from standalone PNG/JPEG images via OCR."""
    from PIL import Image, ImageDraw

    from nexusai.ingestion.loaders import ImageLoader

    img_path = tmp_path / "placement_notice.png"
    img = Image.new("RGB", (500, 150), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.text((15, 40), "Google Placement Drive 2026", fill=(0, 0, 0))
    img.save(str(img_path), format="PNG")

    loader = ImageLoader(img_path)
    docs = loader.load()
    assert len(docs) == 1
    assert docs[0].doc_type == DocumentType.IMAGE
    assert "Google" in docs[0].content or "Placement" in docs[0].content
    assert docs[0].metadata.get("is_ocr") is True


def test_async_ingestion_queue(tmp_path: Path):
    """IngestionQueue processes document in separate background pool."""
    import time

    from nexusai.config import get_settings
    from nexusai.db.repository import get_repository
    from nexusai.embeddings import MockEmbeddings
    from nexusai.ingestion.pipeline import IngestionPipeline
    from nexusai.ingestion.queue import IngestionQueue
    from nexusai.retrieval.hybrid_search import BM25Index, HybridRetriever
    from nexusai.retrieval.vector_store import QdrantVectorStore

    test_file = tmp_path / "async_notes.txt"
    test_file.write_text("Comprehensive notes on distributed systems.", encoding="utf-8")

    vstore = QdrantVectorStore("test_async_vstore", in_memory=True, embeddings=MockEmbeddings(64))
    retriever = HybridRetriever(vector_store=vstore, bm25_index=BM25Index())
    pipeline = IngestionPipeline()
    repo = get_repository()
    settings = get_settings()

    queue = IngestionQueue(max_workers=2)
    user = repo.create_user(
        email=f"async_{time.time()}@example.com",
        password="Password123!",
        name="Async User",
    )
    job = queue.submit_job(
        user_id=user["id"],
        filename="async_notes.txt",
        dest_path=test_file,
        content_hash=f"mock_hash_async_{time.time()}",
        file_size=len(test_file.read_bytes()),
        ingestion_pipeline=pipeline,
        retriever=retriever,
        repo=repo,
        settings=settings,
    )

    # Wait for completion
    for _ in range(50):
        if job.status in ("completed", "failed"):
            break
        time.sleep(0.05)

    assert job.status == "completed"
    assert job.chunks_indexed > 0
    assert job.document_id is not None


def test_excel_loader_xlsx(tmp_path: Path):
    import openpyxl

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Placements"
    ws.append(["Company", "CTC", "Role"])
    ws.append(["Acme Corp", "24 LPA", "Backend Engineer"])
    ws.append(["Beta AI", "30 LPA", "ML Engineer"])
    xlsx_path = tmp_path / "placements.xlsx"
    wb.save(str(xlsx_path))

    from nexusai.ingestion.detector import detect_document_type

    assert detect_document_type(xlsx_path) == DocumentType.EXCEL
    docs = DocumentLoaderFactory.load_file(xlsx_path)
    assert len(docs) >= 1
    assert docs[0].doc_type == DocumentType.EXCEL
    assert "Acme Corp" in docs[0].content
    assert "ML Engineer" in docs[0].content
    assert docs[0].metadata.get("loader_backend") == "langchain"


def test_langchain_loaders_skip_ocr_on_pdf_by_default(
    tmp_path: Path, sample_txt_file: Path, sample_csv_file: Path, monkeypatch
):
    from PIL import Image, ImageDraw
    from nexusai.ingestion.ocr import OCREngine

    def _forbid_ocr(*args, **kwargs):
        raise AssertionError("OCR should not run on PDFs when enable_pdf_ocr is False")

    monkeypatch.setattr(OCREngine, "extract_from_image", _forbid_ocr)

    img = Image.new("RGB", (400, 120), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.text((10, 30), "Image only page", fill=(0, 0, 0))
    img_pdf = tmp_path / "image_only.pdf"
    img.save(str(img_pdf), format="PDF")

    txt_docs = DocumentLoaderFactory.load_file(sample_txt_file)
    csv_docs = DocumentLoaderFactory.load_file(sample_csv_file)
    pdf_docs = DocumentLoaderFactory.load_file(img_pdf)

    assert txt_docs[0].metadata.get("loader_backend") == "langchain"
    assert csv_docs[0].metadata.get("loader_backend") == "langchain"
    assert isinstance(pdf_docs, list)
    assert pdf_docs == []


def test_audio_loader_wav_metadata_fallback(tmp_path: Path, monkeypatch):
    import wave
    from nexusai.config import reset_settings
    from nexusai.ingestion.detector import detect_document_type

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    reset_settings()

    wav_path = tmp_path / "meeting_note.wav"
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes(b"\x00\x00" * 16000)

    try:
        assert detect_document_type(wav_path) == DocumentType.AUDIO
        docs = DocumentLoaderFactory.load_file(wav_path)
        assert len(docs) == 1
        assert docs[0].doc_type == DocumentType.AUDIO
        assert "meeting_note.wav" in docs[0].content
        assert "16000" in docs[0].content
    finally:
        monkeypatch.undo()
        reset_settings()


def test_image_loader_non_text_fallback(tmp_path: Path, monkeypatch):
    from PIL import Image
    from nexusai.ingestion.ocr import OCREngine, OCRResult

    monkeypatch.setattr(
        OCREngine,
        "extract_from_image",
        lambda self, data: OCRResult(text="", confidence=0.0, engine="none"),
    )

    img_path = tmp_path / "photo_blank.png"
    Image.new("RGB", (120, 80), color=(40, 120, 200)).save(str(img_path), format="PNG")

    docs = DocumentLoaderFactory.load_file(img_path)
    assert len(docs) == 1
    assert docs[0].doc_type == DocumentType.IMAGE
    assert "photo_blank.png" in docs[0].content
    assert "120x80" in docs[0].content


def test_zip_and_code_document_loaders(tmp_path: Path):
    import zipfile
    from nexusai.ingestion.detector import detect_document_type

    py_path = tmp_path / "helper.py"
    py_path.write_text("def greet():\n    return 'hello nexus'\n", encoding="utf-8")
    assert detect_document_type(py_path) == DocumentType.TXT
    py_docs = DocumentLoaderFactory.load_file(py_path)
    assert len(py_docs) == 1
    assert "hello nexus" in py_docs[0].content

    zip_path = tmp_path / "project_bundle.zip"
    with zipfile.ZipFile(zip_path, "w") as zf:
        zf.writestr("src/app.py", "print('from zip bundle')\n")
        zf.writestr("README.md", "# Bundle Docs\nIndexed archive.")

    assert detect_document_type(zip_path) == DocumentType.ARCHIVE
    zip_docs = DocumentLoaderFactory.load_file(zip_path)
    assert len(zip_docs) >= 2
    combined = "\n".join(d.content for d in zip_docs)
    assert "from zip bundle" in combined
    assert "Indexed archive" in combined


def test_audio_loader_whisper_backup_when_gemini_fails(tmp_path: Path, monkeypatch):
    import wave
    from nexusai.ingestion.loaders import AudioLoader

    wav_path = tmp_path / "backup_voice.wav"
    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(16000)
        wf.writeframes(b"\x00\x00" * 1600)

    monkeypatch.setattr(AudioLoader, "_try_gemini_transcribe", lambda self, *a, **kw: None)
    monkeypatch.setattr(
        AudioLoader,
        "_try_whisper_transcribe",
        lambda self, audio_bytes, suffix=".wav": "Explain retrieval augmented generation",
    )

    docs = AudioLoader(wav_path).load()
    assert len(docs) == 1
    assert "Explain retrieval augmented generation" in docs[0].content
    assert docs[0].metadata.get("transcribed") is True
    assert docs[0].metadata.get("transcription_engine") == "whisper_local"


