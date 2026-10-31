"""Chunking strategies including character and recursive splitting."""

from __future__ import annotations

from typing import List, Optional

from nexusai.chunking.base import BaseChunker


class CharacterChunker(BaseChunker):
    """Splits text using fixed-size character windows with overlap."""

    def split_text(self, text: str) -> List[str]:
        if not text:
            return []

        chunks: List[str] = []
        step = self.chunk_size - self.chunk_overlap
        for i in range(0, len(text), step):
            chunk = text[i : i + self.chunk_size]
            chunks.append(chunk)
            if i + self.chunk_size >= len(text):
                break
        return chunks


class RecursiveTokenChunker(BaseChunker):
    """Splits text recursively using hierarchical separators."""

    def __init__(
        self,
        chunk_size: int = 500,
        chunk_overlap: int = 50,
        separators: Optional[List[str]] = None,
    ):
        super().__init__(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
        self.separators = separators or ["\n\n", "\n", ". ", " ", ""]

    def _split_with_separator(self, text: str, separator: str) -> List[str]:
        if not separator:
            return list(text)
        return text.split(separator)

    def split_text(self, text: str) -> List[str]:
        if not text:
            return []

        # Recursively break into segments that fit within chunk_size
        return self._recursive_split(text, self.separators)

    def _recursive_split(self, text: str, separators: List[str]) -> List[str]:
        final_chunks: List[str] = []
        separator = separators[-1]
        new_separators: List[str] = []

        for i, sep in enumerate(separators):
            if sep == "" or sep in text:
                separator = sep
                new_separators = separators[i + 1 :]
                break

        splits = self._split_with_separator(text, separator)
        good_splits: List[str] = []

        for piece in splits:
            if len(piece) <= self.chunk_size:
                good_splits.append(piece)
            else:
                if new_separators:
                    other_chunks = self._recursive_split(piece, new_separators)
                    good_splits.extend(other_chunks)
                else:
                    good_splits.append(piece)

        # Merge pieces back up to chunk_size respecting chunk_overlap
        current_chunk: List[str] = []
        current_length = 0

        for s in good_splits:
            s_len = len(s) + (len(separator) if current_chunk else 0)
            if current_length + s_len > self.chunk_size and current_chunk:
                merged = separator.join(current_chunk)
                final_chunks.append(merged)
                # Keep overlap if possible
                current_chunk = [s]
                current_length = len(s)
            else:
                current_chunk.append(s)
                current_length += s_len

        if current_chunk:
            final_chunks.append(separator.join(current_chunk))

        return [c.strip() for c in final_chunks if c.strip()]
