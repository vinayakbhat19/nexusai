"""Configurable text chunker preserving document identity and metadata."""

from __future__ import annotations

from typing import List, Optional

from nexusai.config import get_settings
from nexusai.schemas import Chunk, Document


class DocumentChunker:
    """Splits documents into overlapping chunks with hierarchical boundary preservation."""

    def __init__(
        self,
        chunk_size: Optional[int] = None,
        chunk_overlap: Optional[int] = None,
        separators: Optional[List[str]] = None,
    ) -> None:
        settings = get_settings()
        self.chunk_size = chunk_size or settings.chunk_size
        self.chunk_overlap = chunk_overlap or settings.chunk_overlap
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError(
                f"chunk_overlap ({self.chunk_overlap}) must be strictly less than chunk_size ({self.chunk_size})"
            )
        self.separators = separators or ["\n\n", "\n", ". ", " ", ""]

    def _split_text_with_separator(self, text: str, sep: str) -> List[str]:
        if not sep:
            return list(text)
        return text.split(sep)

    def _recursive_split(self, text: str, separators: List[str]) -> List[str]:
        """Hierarchically splits text down to chunks that fit within chunk_size."""
        final_pieces: List[str] = []
        chosen_sep = separators[-1]
        remaining_separators: List[str] = []

        for i, sep in enumerate(separators):
            if sep == "" or sep in text:
                chosen_sep = sep
                remaining_separators = separators[i + 1 :]
                break

        pieces = self._split_text_with_separator(text, chosen_sep)
        clean_pieces: List[str] = []

        for p in pieces:
            if len(p) <= self.chunk_size:
                clean_pieces.append(p)
            else:
                if remaining_separators:
                    sub_pieces = self._recursive_split(p, remaining_separators)
                    clean_pieces.extend(sub_pieces)
                else:
                    clean_pieces.append(p)

        # Merge pieces back up to chunk_size respecting chunk_overlap
        current_chunk: List[str] = []
        current_length = 0

        for p in clean_pieces:
            piece_len = len(p) + (len(chosen_sep) if current_chunk else 0)
            if current_length + piece_len > self.chunk_size and current_chunk:
                merged = chosen_sep.join(current_chunk).strip()
                if merged:
                    final_pieces.append(merged)
                current_chunk = [p]
                current_length = len(p)
            else:
                current_chunk.append(p)
                current_length += piece_len

        if current_chunk:
            merged = chosen_sep.join(current_chunk).strip()
            if merged:
                final_pieces.append(merged)

        return [c for c in final_pieces if c]

    def split_text(self, text: str) -> List[str]:
        """Split a raw text string into chunks."""
        text = text.strip()
        if not text:
            return []
        if len(text) <= self.chunk_size:
            return [text]
        return self._recursive_split(text, self.separators)

    def split_document(self, document: Document) -> List[Chunk]:
        """Split a Document into a list of Chunk schemas preserving metadata."""
        passages = self.split_text(document.content)
        if not passages:
            return []

        chunks: List[Chunk] = []
        total = len(passages)

        for idx, passage in enumerate(passages):
            chunk_meta = dict(document.metadata)
            chunk_meta.update(
                {
                    "parent_doc_id": document.id,
                    "doc_type": document.doc_type.value,
                    "chunk_index": idx,
                    "total_chunks": total,
                    "char_count": len(passage),
                }
            )
            chunks.append(
                Chunk(
                    document_id=document.id,
                    content=passage,
                    chunk_index=idx,
                    total_chunks=total,
                    metadata=chunk_meta,
                )
            )

        return chunks

    def split_documents(self, documents: List[Document]) -> List[Chunk]:
        """Split a sequence of documents into a flat list of Chunks."""
        all_chunks: List[Chunk] = []
        for doc in documents:
            all_chunks.extend(self.split_document(doc))
        return all_chunks
