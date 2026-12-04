"""Content-based file type detection via magic bytes and structure inspection."""

from __future__ import annotations

import csv
import io
import zipfile
from pathlib import Path
from typing import Optional

from nexusai.schemas import DocumentType


def detect_document_type(
    file_path: str | Path,
    content_bytes: Optional[bytes] = None,
) -> DocumentType:
    """Inspect initial bytes and content structure to determine document format,

    independent of file extension.
    """
    path = Path(file_path)
    if content_bytes is None:
        if not path.is_file():
            return DocumentType.UNKNOWN
        try:
            with open(path, "rb") as f:
                header = f.read(4096)
        except Exception:
            return DocumentType.UNKNOWN
    else:
        header = content_bytes[:4096]

    if not header:
        return DocumentType.UNKNOWN

    # 1. PDF magic bytes (%PDF-)
    if header.startswith(b"%PDF-"):
        return DocumentType.PDF

    # 2. Image formats (PNG, JPEG, WebP, GIF, BMP, TIFF)
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return DocumentType.IMAGE
    if header.startswith(b"\xff\xd8\xff"):
        return DocumentType.IMAGE
    if header.startswith(b"RIFF") and len(header) >= 12 and header[8:12] == b"WEBP":
        return DocumentType.IMAGE
    if header.startswith((b"GIF87a", b"GIF89a")):
        return DocumentType.IMAGE
    if header.startswith(b"BM"):
        return DocumentType.IMAGE
    if header.startswith((b"II*\x00", b"MM\x00*")):
        return DocumentType.IMAGE

    # 2b. Audio formats (WAV, MP3, OGG, FLAC, M4A/MP4, WebM)
    if header.startswith(b"RIFF") and len(header) >= 12 and header[8:12] == b"WAVE":
        return DocumentType.AUDIO
    if header.startswith(b"ID3") or (len(header) >= 2 and header[0] == 0xFF and header[1] in (0xFB, 0xF3, 0xF2)):
        return DocumentType.AUDIO
    if header.startswith(b"OggS"):
        return DocumentType.AUDIO
    if header.startswith(b"fLaC"):
        return DocumentType.AUDIO
    if len(header) >= 8 and header[4:8] == b"ftyp" and path.suffix.lower() in (".m4a", ".aac", ".mp4"):
        return DocumentType.AUDIO
    if header.startswith(b"\x1a\x45\xdf\xa3") and path.suffix.lower() in (".webm", ".opus"):
        return DocumentType.AUDIO

    # 3. ZIP-based formats (DOCX, XLSX, generic ZIP archive) and legacy Excel (.xls)
    if header.startswith(b"PK\x03\x04"):
        try:
            source = io.BytesIO(content_bytes) if content_bytes is not None else path
            with zipfile.ZipFile(source, "r") as zf:
                names = zf.namelist()
                if any(n.startswith("word/") for n in names):
                    return DocumentType.DOCX
                if any(n.startswith("xl/") for n in names):
                    return DocumentType.EXCEL
            return DocumentType.ARCHIVE
        except Exception:
            pass
    if header.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1") and path.suffix.lower() == ".xls":
        return DocumentType.EXCEL

    # 4. Text-based formats (CSV, MD, TXT)
    # Check if header contains binary/null bytes (non-text)
    if b"\x00" in header:
        return DocumentType.UNKNOWN

    try:
        text_sample = header.decode("utf-8")
    except UnicodeDecodeError:
        try:
            text_sample = header.decode("latin-1")
        except Exception:
            return DocumentType.UNKNOWN

    # Check for Markdown indicators (skip explicit code/json extensions so they parse as text cleanly)
    ext = path.suffix.lower()
    if ext == ".svg" and "<svg" in text_sample.lower():
        return DocumentType.IMAGE

    lines = text_sample.splitlines()
    if ext in ("", ".md", ".markdown") and any(
        line.strip().startswith(("#", "```", "---", "- [ ]", "* ")) for line in lines[:10]
    ):
        return DocumentType.MD

    # Check for CSV/TSV structure
    if ext in ("", ".csv", ".tsv"):
        try:
            delim = "\t" if ext == ".tsv" else ","
            reader = csv.reader(io.StringIO(text_sample), delimiter=delim)
            sample_rows = [row for row in [next(reader, None), next(reader, None), next(reader, None)] if row]
            if len(sample_rows) >= 2:
                first_len = len(sample_rows[0])
                if first_len > 1 and all(len(r) == first_len for r in sample_rows):
                    return DocumentType.CSV
        except Exception:
            pass

    # Fallback to extension check via DocumentType mapping
    mapped = DocumentType.from_extension(ext)
    if mapped != DocumentType.UNKNOWN:
        return mapped
    if ext == "":
        return DocumentType.TXT

    from nexusai.config import get_settings

    settings = get_settings()
    if ext in settings.supported_extensions:
        return DocumentType.TXT

    return DocumentType.UNKNOWN
