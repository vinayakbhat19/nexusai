"""Document loaders supporting PDF, TXT, Markdown, DOCX, and CSV formats."""

from __future__ import annotations

import csv
import io
import re
from abc import ABC, abstractmethod
from pathlib import Path
from typing import List, Optional

from nexusai.config import get_settings
from nexusai.schemas import Document, DocumentType


class IngestionError(Exception):
    """Raised when document ingestion or loading fails."""

    pass


class BaseLoader(ABC):
    """Abstract base class for all file and data loaders."""

    def __init__(self, file_path: str | Path) -> None:
        self.file_path = Path(file_path)
        self.settings = get_settings()

    def validate_file(self) -> None:
        """Validate file presence, readability, and size constraints."""
        if not self.file_path.is_file():
            raise FileNotFoundError(f"File not found: {self.file_path}")

        file_size_mb = self.file_path.stat().st_size / (1024 * 1024)
        if file_size_mb > self.settings.max_file_size_mb:
            raise IngestionError(
                f"File {self.file_path.name} ({file_size_mb:.2f} MB) exceeds maximum allowed size "
                f"({self.settings.max_file_size_mb} MB)."
            )

    @abstractmethod
    def load(self) -> List[Document]:
        """Load and parse document contents into one or more Document instances."""
        pass


class TextLoader(BaseLoader):
    """Loader for plain text and Markdown files."""

    def load(self) -> List[Document]:
        self.validate_file()
        ext = self.file_path.suffix.lower()
        doc_type = DocumentType.MD if ext in (".md", ".markdown") else DocumentType.TXT

        # Attempt UTF-8 with fallback to Latin-1
        try:
            content = self.file_path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            content = self.file_path.read_text(encoding="latin-1")

        if not content.strip():
            return []

        doc = Document(
            content=content,
            metadata={
                "source": str(self.file_path.resolve()),
                "filename": self.file_path.name,
                "file_extension": ext,
                "file_size_bytes": self.file_path.stat().st_size,
            },
            doc_type=doc_type,
        )
        return [doc]


class PDFLoader(BaseLoader):
    """Loader for PDF documents with per-page extraction and page metadata preservation."""

    def load(self) -> List[Document]:
        self.validate_file()
        try:
            import pypdf
        except ImportError:
            raise IngestionError("pypdf is required to parse PDF documents. Install via `pip install pypdf`.")

        documents: List[Document] = []
        try:
            reader = pypdf.PdfReader(str(self.file_path))
            total_pages = len(reader.pages)

            for page_idx, page in enumerate(reader.pages, start=1):
                raw_text = page.extract_text() or ""
                # Normalize PDF text layout so split words/newlines form natural sentences
                cleaned = re.sub(r"[ \t\r\f\v]+", " ", raw_text)
                cleaned = re.sub(r"(?<!\n)\n(?!\n)", " ", cleaned)
                page_text = re.sub(r"\n\s*\n+", "\n\n", cleaned).strip()
                if page_text:
                    documents.append(
                        Document(
                            content=page_text,
                            metadata={
                                "source": str(self.file_path.resolve()),
                                "filename": self.file_path.name,
                                "file_extension": ".pdf",
                                "page": page_idx,
                                "total_pages": total_pages,
                            },
                            doc_type=DocumentType.PDF,
                        )
                    )
        except Exception as e:
            raise IngestionError(f"Failed to parse PDF {self.file_path.name}: {e}") from e

        return documents


class DocxLoader(BaseLoader):
    """Loader for Microsoft Word (.docx) files."""

    def load(self) -> List[Document]:
        self.validate_file()
        try:
            import docx
        except ImportError:
            raise IngestionError("python-docx is required to parse DOCX files. Install via `pip install python-docx`.")

        try:
            doc = docx.Document(str(self.file_path))
            text_blocks: List[str] = []

            for paragraph in doc.paragraphs:
                p_text = paragraph.text.strip()
                if p_text:
                    text_blocks.append(p_text)

            for table in doc.tables:
                for row in table.rows:
                    row_cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                    if row_cells:
                        text_blocks.append(" | ".join(row_cells))

            content = "\n\n".join(text_blocks)
            if not content.strip():
                return []

            return [
                Document(
                    content=content,
                    metadata={
                        "source": str(self.file_path.resolve()),
                        "filename": self.file_path.name,
                        "file_extension": ".docx",
                    },
                    doc_type=DocumentType.DOCX,
                )
            ]
        except Exception as e:
            raise IngestionError(f"Failed to parse DOCX {self.file_path.name}: {e}") from e


class CSVLoader(BaseLoader):
    """Loader for CSV files, extracting rows and column headers into readable text."""

    def __init__(self, file_path: str | Path, max_rows: Optional[int] = 5000) -> None:
        super().__init__(file_path)
        self.max_rows = max_rows

    def load(self) -> List[Document]:
        self.validate_file()
        try:
            text = self.file_path.read_text(encoding="utf-8", errors="replace")
            reader = csv.reader(io.StringIO(text))
            rows = list(reader)

            if not rows:
                return []

            headers = rows[0]
            row_texts: List[str] = [f"Columns: {', '.join(headers)}"]

            data_rows = rows[1 : self.max_rows + 1] if self.max_rows else rows[1:]
            for i, r in enumerate(data_rows, start=1):
                paired = [f"{col}: {val}" for col, val in zip(headers, r) if val.strip()]
                if paired:
                    row_texts.append(f"Row {i}: {', '.join(paired)}")

            content = "\n".join(row_texts)
            return [
                Document(
                    content=content,
                    metadata={
                        "source": str(self.file_path.resolve()),
                        "filename": self.file_path.name,
                        "file_extension": ".csv",
                        "total_rows": len(rows) - 1,
                        "columns": headers,
                    },
                    doc_type=DocumentType.CSV,
                )
            ]
        except Exception as e:
            raise IngestionError(f"Failed to parse CSV {self.file_path.name}: {e}") from e


class DocumentLoaderFactory:
    """Factory for selecting and instantiating appropriate document loaders."""

    @classmethod
    def get_loader(cls, file_path: str | Path) -> BaseLoader:
        path = Path(file_path)
        ext = path.suffix.lower()

        if ext in (".txt", ".md", ".markdown"):
            return TextLoader(path)
        elif ext == ".pdf":
            return PDFLoader(path)
        elif ext == ".docx":
            return DocxLoader(path)
        elif ext == ".csv":
            return CSVLoader(path)
        else:
            raise ValueError(f"Unsupported file format: '{ext}'. Supported formats: .pdf, .txt, .md, .docx, .csv")

    @classmethod
    def load_file(cls, file_path: str | Path) -> List[Document]:
        loader = cls.get_loader(file_path)
        return loader.load()
