"""Document ingestion and chunking pipeline."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, List, Optional, Tuple

from nexusai.chunking.chunker import DocumentChunker
from nexusai.config import get_settings
from nexusai.ingestion.loaders import DocumentLoaderFactory, IngestionError
from nexusai.schemas import Chunk, Document

logger = logging.getLogger(__name__)


class IngestionPipeline:
    """Coordinates document loading, validation, and chunking."""

    def __init__(
        self,
        chunker: Optional[DocumentChunker] = None,
    ) -> None:
        self.settings = get_settings()
        self.chunker = chunker or DocumentChunker()

    def process_file(self, file_path: str | Path) -> Tuple[List[Document], List[Chunk]]:
        """Load and chunk a single document file."""
        path = Path(file_path)
        documents = DocumentLoaderFactory.load_file(path)
        chunks = self.chunker.split_documents(documents)
        return documents, chunks

    def process_directory(
        self,
        directory_path: str | Path,
        recursive: bool = True,
    ) -> Tuple[List[Document], List[Chunk]]:
        """Scan a directory, load all matching files, and chunk them."""
        dir_path = Path(directory_path)
        if not dir_path.is_dir():
            raise NotADirectoryError(f"Directory not found: {dir_path}")

        all_docs: List[Document] = []
        all_chunks: List[Chunk] = []
        extensions = set(self.settings.supported_extensions)

        pattern = "**/*" if recursive else "*"
        for file_path in dir_path.glob(pattern):
            if file_path.is_file() and file_path.suffix.lower() in extensions:
                try:
                    docs, chunks = self.process_file(file_path)
                    all_docs.extend(docs)
                    all_chunks.extend(chunks)
                except IngestionError as e:
                    logger.warning(f"Ingestion failed for {file_path}: {e}")
                except Exception as e:
                    logger.error(f"Unexpected error loading {file_path}: {e}", exc_info=True)

        return all_docs, all_chunks

    def ingest_path(
        self,
        target_path: str | Path,
        vector_store: Optional[Any] = None,
    ) -> int:
        """High-level ingestion method. Returns total chunks generated and indexed."""
        path = Path(target_path)
        if path.is_file():
            _, chunks = self.process_file(path)
        elif path.is_dir():
            _, chunks = self.process_directory(path)
        else:
            raise FileNotFoundError(f"Path does not exist: {target_path}")

        if vector_store is not None and chunks:
            vector_store.add_chunks(chunks)

        return len(chunks)
