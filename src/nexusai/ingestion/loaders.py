"""Document loaders supporting PDF, TXT, Markdown, DOCX, and CSV formats."""

from __future__ import annotations

import csv
import io
import logging
import re
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, List, Optional

from nexusai.config import get_settings
from nexusai.ingestion.detector import detect_document_type
from nexusai.ingestion.ocr import OCREngine
from nexusai.schemas import Document, DocumentType

logger = logging.getLogger(__name__)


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
    """Loader for plain text and Markdown files backed by LangChain TextLoader."""

    def load(self) -> List[Document]:
        self.validate_file()
        ext = self.file_path.suffix.lower()
        doc_type = DocumentType.MD if ext in (".md", ".markdown") else DocumentType.TXT

        from langchain_community.document_loaders import TextLoader as LCTextLoader

        try:
            lc_docs = LCTextLoader(
                str(self.file_path),
                encoding="utf-8",
                autodetect_encoding=True,
            ).load()
            content = "\n\n".join(d.page_content for d in lc_docs if d.page_content)
        except Exception:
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
                "loader_backend": "langchain",
            },
            doc_type=doc_type,
        )
        return [doc]


class PDFLoader(BaseLoader):
    """Fast PDF loader backed by LangChain PyPDFLoader (no slow per-page OCR by default)."""

    def __init__(self, file_path: str | Path, enable_ocr: Optional[bool] = None) -> None:
        super().__init__(file_path)
        self.enable_ocr = (
            self.settings.enable_pdf_ocr if enable_ocr is None else enable_ocr
        )

    def load(self) -> List[Document]:
        self.validate_file()
        try:
            import pypdf
            from langchain_community.document_loaders import PyPDFLoader as LCPyPDFLoader
        except ImportError:
            raise IngestionError(
                "langchain-community and pypdf are required to parse PDF documents."
            )

        documents: List[Document] = []
        try:
            lc_docs = LCPyPDFLoader(str(self.file_path)).load()
            total_pages = len(lc_docs)

            for idx, lc_doc in enumerate(lc_docs, start=1):
                raw_text = lc_doc.page_content or ""
                cleaned = re.sub(r"[ \t\r\f\v]+", " ", raw_text)
                cleaned = re.sub(r"(?<!\n)\n(?!\n)", " ", cleaned)
                page_text = re.sub(r"\n\s*\n+", "\n\n", cleaned).strip()
                page_num = int(lc_doc.metadata.get("page", idx - 1)) + 1

                if page_text:
                    documents.append(
                        Document(
                            content=page_text,
                            metadata={
                                "source": str(self.file_path.resolve()),
                                "filename": self.file_path.name,
                                "file_extension": ".pdf",
                                "page": page_num,
                                "total_pages": total_pages,
                                "loader_backend": "langchain",
                            },
                            doc_type=DocumentType.PDF,
                        )
                    )

            # Optional OCR fallback only when explicitly enabled and native pages are blank
            if self.enable_ocr and (not documents or total_pages > len(documents)):
                reader = pypdf.PdfReader(str(self.file_path))
                extracted_pages = {d.metadata.get("page") for d in documents}
                engine = OCREngine.get_instance()
                for page_idx, page in enumerate(reader.pages, start=1):
                    if page_idx in extracted_pages:
                        continue
                    if hasattr(page, "images") and len(page.images) > 0:
                        ocr_blocks: List[str] = []
                        ocr_engine_name = None
                        for img_obj in page.images:
                            try:
                                ocr_res = engine.extract_from_image(img_obj.data)
                                if ocr_res.text:
                                    ocr_blocks.append(ocr_res.text)
                                    ocr_engine_name = ocr_res.engine
                            except Exception as err:
                                logger.warning(f"Failed to OCR page image in {self.file_path.name}: {err}")
                        if ocr_blocks:
                            documents.append(
                                Document(
                                    content="\n\n".join(ocr_blocks).strip(),
                                    metadata={
                                        "source": str(self.file_path.resolve()),
                                        "filename": self.file_path.name,
                                        "file_extension": ".pdf",
                                        "page": page_idx,
                                        "total_pages": len(reader.pages),
                                        "is_ocr": True,
                                        "ocr_engine": ocr_engine_name or "rapidocr",
                                        "loader_backend": "langchain",
                                    },
                                    doc_type=DocumentType.PDF,
                                )
                            )
                documents.sort(key=lambda d: int(d.metadata.get("page", 0)))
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
    """Loader for CSV and TSV files backed by LangChain CSVLoader."""

    def __init__(self, file_path: str | Path, max_rows: Optional[int] = 5000) -> None:
        super().__init__(file_path)
        self.max_rows = max_rows

    def load(self) -> List[Document]:
        self.validate_file()
        try:
            from langchain_community.document_loaders import CSVLoader as LCCSVLoader

            ext = self.file_path.suffix.lower()
            delimiter = "\t" if ext == ".tsv" else ","
            text = self.file_path.read_text(encoding="utf-8", errors="replace")
            raw_rows = list(csv.reader(io.StringIO(text), delimiter=delimiter))
            if not raw_rows:
                return []

            headers = raw_rows[0]
            lc_docs = LCCSVLoader(
                file_path=str(self.file_path),
                encoding="utf-8",
                csv_args={"delimiter": delimiter},
            ).load()
            limited_docs = lc_docs[: self.max_rows] if self.max_rows else lc_docs

            row_texts: List[str] = [f"Columns: {', '.join(headers)}"]
            for i, lc_doc in enumerate(limited_docs, start=1):
                row_pairs = [
                    line.strip()
                    for line in lc_doc.page_content.splitlines()
                    if line.strip() and not line.strip().endswith(":")
                ]
                if row_pairs:
                    row_texts.append(f"Row {i}: {', '.join(row_pairs)}")

            content = "\n".join(row_texts)
            return [
                Document(
                    content=content,
                    metadata={
                        "source": str(self.file_path.resolve()),
                        "filename": self.file_path.name,
                        "file_extension": ext or ".csv",
                        "total_rows": max(0, len(raw_rows) - 1),
                        "columns": headers,
                        "loader_backend": "langchain",
                    },
                    doc_type=DocumentType.CSV,
                )
            ]
        except Exception as e:
            raise IngestionError(f"Failed to parse CSV {self.file_path.name}: {e}") from e


class ExcelLoader(BaseLoader):
    """Loader for Excel workbooks (.xlsx/.xls) normalizing sheets into LangChain-compatible Documents."""

    def __init__(self, file_path: str | Path, max_rows: Optional[int] = 5000) -> None:
        super().__init__(file_path)
        self.max_rows = max_rows

    def load(self) -> List[Document]:
        self.validate_file()
        try:
            import openpyxl
            from langchain_core.documents import Document as LCDocument
        except ImportError:
            raise IngestionError(
                "openpyxl and langchain-core are required to parse Excel files."
            )

        try:
            wb = openpyxl.load_workbook(str(self.file_path), read_only=True, data_only=True)
            sheet_blocks: List[LCDocument] = []
            sheet_names = list(wb.sheetnames)

            for sheet_name in sheet_names:
                ws = wb[sheet_name]
                rows = list(ws.iter_rows(values_only=True))
                non_empty_rows = [
                    ["" if v is None else str(v).strip() for v in r]
                    for r in rows
                    if any(v is not None and str(v).strip() for v in r)
                ]
                if not non_empty_rows:
                    continue

                headers = non_empty_rows[0]
                lines: List[str] = [
                    f"Sheet: {sheet_name}",
                    f"Columns: {', '.join(h for h in headers if h)}",
                ]
                data_rows = (
                    non_empty_rows[1 : self.max_rows + 1]
                    if self.max_rows
                    else non_empty_rows[1:]
                )
                for idx, row_vals in enumerate(data_rows, start=1):
                    paired = [
                        f"{col or f'Col{c_idx + 1}'}: {val}"
                        for c_idx, (col, val) in enumerate(zip(headers, row_vals))
                        if val
                    ]
                    if paired:
                        lines.append(f"Row {idx}: {', '.join(paired)}")

                sheet_blocks.append(
                    LCDocument(
                        page_content="\n".join(lines),
                        metadata={"sheet_name": sheet_name},
                    )
                )

            wb.close()
            if not sheet_blocks:
                return []

            content = "\n\n".join(d.page_content for d in sheet_blocks)
            return [
                Document(
                    content=content,
                    metadata={
                        "source": str(self.file_path.resolve()),
                        "filename": self.file_path.name,
                        "file_extension": self.file_path.suffix.lower(),
                        "total_sheets": len(sheet_blocks),
                        "sheet_names": [d.metadata["sheet_name"] for d in sheet_blocks],
                        "loader_backend": "langchain",
                    },
                    doc_type=DocumentType.EXCEL,
                )
            ]
        except Exception as e:
            raise IngestionError(f"Failed to parse Excel {self.file_path.name}: {e}") from e


class ImageLoader(BaseLoader):
    """Loader for image files (.png, .jpg, .jpeg, .webp, .gif, .bmp, .tiff, .svg) with OCR + metadata fallback."""

    def load(self) -> List[Document]:
        self.validate_file()
        ext = self.file_path.suffix.lower()
        file_size = self.file_path.stat().st_size

        if ext == ".svg":
            svg_text = self.file_path.read_text(encoding="utf-8", errors="replace").strip()
            if not svg_text:
                return []
            return [
                Document(
                    content=svg_text,
                    metadata={
                        "source": str(self.file_path.resolve()),
                        "filename": self.file_path.name,
                        "file_extension": ext,
                        "file_size_bytes": file_size,
                    },
                    doc_type=DocumentType.IMAGE,
                )
            ]

        with open(self.file_path, "rb") as f:
            data = f.read()

        ocr_engine = OCREngine.get_instance()
        ocr_res = ocr_engine.extract_from_image(data)
        extracted_text = (ocr_res.text or "").strip()

        width, height, img_format = None, None, ext.lstrip(".").upper()
        try:
            from PIL import Image

            with Image.open(io.BytesIO(data)) as pil_img:
                width, height = pil_img.size
                img_format = pil_img.format or img_format
        except Exception:
            pass

        if not extracted_text:
            dims = f"{width}x{height} " if width and height else ""
            extracted_text = (
                f"Uploaded image file: {self.file_path.name} "
                f"({dims}{img_format}, {file_size} bytes). "
                "No embedded printed text was detected."
            )

        doc = Document(
            content=extracted_text,
            metadata={
                "source": str(self.file_path.resolve()),
                "filename": self.file_path.name,
                "file_extension": ext,
                "file_size_bytes": file_size,
                "image_dimensions": f"{width}x{height}" if width and height else None,
                "is_ocr": bool(ocr_res.text),
                "ocr_confidence": round(ocr_res.confidence, 4),
                "ocr_engine": ocr_res.engine,
            },
            doc_type=DocumentType.IMAGE,
        )
        return [doc]


class AudioLoader(BaseLoader):
    """Loader for audio files (.mp3, .wav, .m4a, .aac, .ogg, .flac, .webm, .opus)."""

    _whisper_model: Optional[Any] = None

    _AUDIO_MIMES = {
        ".mp3": "audio/mpeg",
        ".wav": "audio/wav",
        ".m4a": "audio/mp4",
        ".aac": "audio/aac",
        ".ogg": "audio/ogg",
        ".opus": "audio/ogg",
        ".flac": "audio/flac",
        ".webm": "audio/webm",
    }

    @classmethod
    def _get_whisper_model(cls) -> Optional[Any]:
        if cls._whisper_model is None:
            try:
                from faster_whisper import WhisperModel

                cls._whisper_model = WhisperModel("tiny", device="cpu", compute_type="int8")
            except Exception as e:
                logger.warning(f"Local faster-whisper initialization failed: {e}")
                return None
        return cls._whisper_model

    def _try_whisper_transcribe(self, audio_bytes: bytes, suffix: str = ".wav") -> Optional[str]:
        """Local faster-whisper backup transcription when Gemini API hits limits or is offline."""
        model = self._get_whisper_model()
        if model is None:
            return None
        import os
        import tempfile

        tmp_path = None
        try:
            with tempfile.NamedTemporaryFile(suffix=suffix or ".wav", delete=False) as tf:
                tf.write(audio_bytes)
                tmp_path = tf.name
            segments, _ = model.transcribe(tmp_path, vad_filter=True)
            transcript = " ".join(seg.text.strip() for seg in segments if seg.text and seg.text.strip()).strip()
            return transcript or None
        except Exception as e:
            logger.warning(f"Local whisper transcription failed: {e}")
            return None
        finally:
            if tmp_path and os.path.exists(tmp_path):
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass

    @classmethod
    def transcribe_audio_bytes(
        cls,
        audio_bytes: bytes,
        mime_type: str = "audio/wav",
        suffix: str = ".wav",
    ) -> tuple[Optional[str], Optional[str]]:
        """Transcribe raw audio bytes via Gemini first, falling back to local faster-whisper."""
        instance = cls.__new__(cls)
        instance.settings = get_settings()
        instance.file_path = Path(f"recording{suffix or '.wav'}")

        if len(audio_bytes) <= 20 * 1024 * 1024:
            gemini_text = instance._try_gemini_transcribe(audio_bytes, mime_type)
            if gemini_text:
                return gemini_text, "gemini"

        whisper_text = instance._try_whisper_transcribe(audio_bytes, suffix=suffix)
        if whisper_text:
            return whisper_text, "whisper_local"

        return None, None

    def _try_gemini_transcribe(self, audio_bytes: bytes, mime_type: str) -> Optional[str]:
        if not self.settings.gemini_api_key:
            return None
        try:
            import base64
            import json
            import urllib.request

            target_model = self.settings.default_gemini_model or "gemini-3.1-flash-lite"
            b64_audio = base64.b64encode(audio_bytes).decode("ascii")
            endpoint = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{target_model}:generateContent?key={self.settings.gemini_api_key}"
            )
            payload = json.dumps(
                {
                    "contents": [
                        {
                            "parts": [
                                {
                                    "text": (
                                        "Transcribe all spoken words in this audio recording verbatim. "
                                        "If there is non-speech audio or music, briefly note what is heard."
                                    )
                                },
                                {"inline_data": {"mime_type": mime_type, "data": b64_audio}},
                            ]
                        }
                    ]
                }
            ).encode("utf-8")
            req = urllib.request.Request(
                endpoint,
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=45) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            candidates = data.get("candidates", [])
            if candidates:
                parts = candidates[0].get("content", {}).get("parts", [])
                text = "".join(p.get("text", "") for p in parts).strip()
                return text or None
        except Exception as e:
            logger.warning(f"Gemini audio transcription fallback failed for {self.file_path.name}: {e}")
        return None

    def load(self) -> List[Document]:
        self.validate_file()
        ext = self.file_path.suffix.lower()
        file_size = self.file_path.stat().st_size
        mime_type = self._AUDIO_MIMES.get(ext, "audio/mpeg")
        audio_bytes = self.file_path.read_bytes()

        meta: dict = {
            "source": str(self.file_path.resolve()),
            "filename": self.file_path.name,
            "file_extension": ext,
            "file_size_bytes": file_size,
            "mime_type": mime_type,
        }

        if ext == ".wav":
            try:
                import wave

                with wave.open(io.BytesIO(audio_bytes), "rb") as wf:
                    channels = wf.getnchannels()
                    rate = wf.getframerate()
                    frames = wf.getnframes()
                    duration_sec = round(frames / float(rate), 2) if rate else 0.0
                    meta["channels"] = channels
                    meta["sample_rate_hz"] = rate
                    meta["duration_seconds"] = duration_sec
            except Exception:
                pass

        transcript = None
        engine = None
        if len(audio_bytes) <= 20 * 1024 * 1024:
            transcript = self._try_gemini_transcribe(audio_bytes, mime_type)
            if transcript:
                engine = "gemini"

        if not transcript:
            transcript = self._try_whisper_transcribe(audio_bytes, suffix=ext or ".wav")
            if transcript:
                engine = "whisper_local"

        if transcript:
            meta["transcribed"] = True
            meta["transcription_engine"] = engine
            content = f"Audio file: {self.file_path.name}\n\nTranscript:\n{transcript}"
        else:
            meta["transcribed"] = False
            details = [f"Audio file: {self.file_path.name}", f"Format: {ext or mime_type}", f"Size: {file_size} bytes"]
            if "sample_rate_hz" in meta:
                details.append(f"Sample rate: {meta['sample_rate_hz']} Hz")
            if "channels" in meta:
                details.append(f"Channels: {meta['channels']}")
            if "duration_seconds" in meta:
                details.append(f"Duration: {meta['duration_seconds']} s")
            content = " | ".join(details)

        return [
            Document(
                content=content,
                metadata=meta,
                doc_type=DocumentType.AUDIO,
            )
        ]


class ZipArchiveLoader(BaseLoader):
    """Safely extracts and loads readable documents/code inside .zip archives."""

    _MAX_FILES = 50
    _MAX_UNCOMPRESSED_BYTES = 25 * 1024 * 1024

    def load(self) -> List[Document]:
        self.validate_file()
        import tempfile
        import zipfile

        docs: List[Document] = []
        total_bytes = 0
        loaded_files = 0

        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                tmp_root = Path(tmpdir).resolve()
                with zipfile.ZipFile(str(self.file_path), "r") as zf:
                    for info in zf.infolist():
                        if info.is_dir() or loaded_files >= self._MAX_FILES:
                            continue
                        if info.file_size <= 0 or info.file_size > 5 * 1024 * 1024:
                            continue
                        if info.flag_bits & 0x1:
                            continue  # skip encrypted zip entries
                        total_bytes += info.file_size
                        if total_bytes > self._MAX_UNCOMPRESSED_BYTES:
                            break

                        rel_parts = Path(info.filename).parts
                        if not rel_parts or any(p in ("..", "__MACOSX") for p in rel_parts):
                            continue
                        dest = (tmp_root / Path(*rel_parts)).resolve()
                        if not str(dest).startswith(str(tmp_root)):
                            continue
                        dest.parent.mkdir(parents=True, exist_ok=True)
                        with zf.open(info, "r") as src, open(dest, "wb") as out:
                            out.write(src.read())

                        if dest.suffix.lower() == ".zip":
                            continue
                        try:
                            inner_docs = DocumentLoaderFactory.load_file(dest)
                            for d in inner_docs:
                                d.metadata["archive_filename"] = self.file_path.name
                                d.metadata["archive_member"] = info.filename
                            docs.extend(inner_docs)
                            loaded_files += 1
                        except Exception:
                            continue
        except Exception as e:
            raise IngestionError(f"Failed to read zip archive {self.file_path.name}: {e}") from e

        if not docs:
            return [
                Document(
                    content=f"Uploaded zip archive: {self.file_path.name} ({self.file_path.stat().st_size} bytes).",
                    metadata={
                        "source": str(self.file_path.resolve()),
                        "filename": self.file_path.name,
                        "file_extension": ".zip",
                    },
                    doc_type=DocumentType.ARCHIVE,
                )
            ]
        return docs


class DocumentLoaderFactory:
    """Factory for selecting and instantiating document loaders via content sniffing."""

    @classmethod
    def get_loader(cls, file_path: str | Path) -> BaseLoader:
        path = Path(file_path)
        doc_type = detect_document_type(path)

        if doc_type == DocumentType.PDF:
            return PDFLoader(path)
        elif doc_type == DocumentType.IMAGE:
            return ImageLoader(path)
        elif doc_type == DocumentType.AUDIO:
            return AudioLoader(path)
        elif doc_type == DocumentType.DOCX:
            return DocxLoader(path)
        elif doc_type == DocumentType.CSV:
            return CSVLoader(path)
        elif doc_type == DocumentType.EXCEL:
            return ExcelLoader(path)
        elif doc_type == DocumentType.ARCHIVE:
            return ZipArchiveLoader(path)
        elif doc_type in (DocumentType.TXT, DocumentType.MD):
            return TextLoader(path)
        else:
            ext = path.suffix.lower()
            mapped = DocumentType.from_extension(ext)
            if mapped == DocumentType.PDF:
                return PDFLoader(path)
            elif mapped == DocumentType.IMAGE:
                return ImageLoader(path)
            elif mapped == DocumentType.AUDIO:
                return AudioLoader(path)
            elif mapped == DocumentType.DOCX:
                return DocxLoader(path)
            elif mapped == DocumentType.CSV:
                return CSVLoader(path)
            elif mapped == DocumentType.EXCEL:
                return ExcelLoader(path)
            elif mapped == DocumentType.ARCHIVE:
                return ZipArchiveLoader(path)
            elif mapped in (DocumentType.TXT, DocumentType.MD):
                return TextLoader(path)
            raise ValueError(
                f"Unsupported file format: '{ext}'. Supported documents, images, audio, spreadsheets, code, and zip archives."
            )

    @classmethod
    def load_file(cls, file_path: str | Path) -> List[Document]:
        loader = cls.get_loader(file_path)
        return loader.load()
