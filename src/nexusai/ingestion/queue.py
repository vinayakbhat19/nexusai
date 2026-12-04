"""Asynchronous ingestion queue decoupled from HTTP request and chat worker threads."""

from __future__ import annotations

import logging
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, Optional

logger = logging.getLogger(__name__)


@dataclass
class IngestionJob:
    """Status and progress metadata for an asynchronous ingestion job."""

    job_id: str
    user_id: str
    filename: str
    status: str  # "queued", "processing", "completed", "failed", "reused"
    progress: float  # 0.0 to 1.0
    document_id: Optional[str] = None
    chunks_indexed: int = 0
    file_size_bytes: int = 0
    error: Optional[str] = None
    created_at: float = 0.0
    completed_at: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class IngestionQueue:
    """Dedicated background worker pool for processing document ingestion jobs."""

    _instance: Optional[IngestionQueue] = None

    def __init__(self, max_workers: int = 2) -> None:
        self.executor = ThreadPoolExecutor(
            max_workers=max_workers,
            thread_name_prefix="ingestion_worker",
        )
        self.jobs: Dict[str, IngestionJob] = {}

    @classmethod
    def get_instance(cls) -> IngestionQueue:
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def get_job(self, job_id: str) -> Optional[IngestionJob]:
        """Look up job status and progress by job_id."""
        return self.jobs.get(job_id)

    def queue_depth(self) -> int:
        """Count pending or active background ingestion jobs (used for Prometheus alerting)."""
        return sum(1 for j in self.jobs.values() if j.status in ("queued", "processing"))

    def submit_job(
        self,
        user_id: str,
        filename: str,
        dest_path: Path,
        content_hash: str,
        file_size: int,
        ingestion_pipeline: Any,
        retriever: Any,
        repo: Any,
        settings: Any,
    ) -> IngestionJob:
        """Submit document for non-blocking asynchronous parsing, chunking, and embedding."""
        job_id = str(uuid.uuid4())
        job = IngestionJob(
            job_id=job_id,
            user_id=user_id,
            filename=filename,
            status="queued",
            progress=0.0,
            file_size_bytes=file_size,
            created_at=time.time(),
        )
        self.jobs[job_id] = job

        self.executor.submit(
            self._process_job,
            job_id,
            dest_path,
            content_hash,
            file_size,
            ingestion_pipeline,
            retriever,
            repo,
            settings,
        )
        return job

    def _process_job(
        self,
        job_id: str,
        dest_path: Path,
        content_hash: str,
        file_size: int,
        ingestion_pipeline: Any,
        retriever: Any,
        repo: Any,
        settings: Any,
    ) -> None:
        job = self.jobs.get(job_id)
        if not job:
            return

        job.status = "processing"
        job.progress = 0.2
        try:
            # Check content deduplication first
            existing = repo.get_document_by_content_hash(content_hash)
            if existing:
                parent_doc_id = existing["id"]
                repo.associate_user_document(
                    user_id=job.user_id,
                    document_id=parent_doc_id,
                    display_filename=job.filename,
                )
                job.document_id = parent_doc_id
                job.chunks_indexed = existing.get("total_chunks", 0)
                job.status = "completed"
                job.progress = 1.0
                job.completed_at = time.time()
                logger.info(f"Ingestion job {job_id} reused deduplicated document {parent_doc_id}")
                return

            docs, chunks = ingestion_pipeline.process_file(dest_path)
            job.progress = 0.6
            parent_doc_id = docs[0].id if docs else str(uuid.uuid4())

            if chunks:
                retriever.index_chunks(chunks)

            job.progress = 0.9

            # Record document metadata
            ext = dest_path.suffix.lower()
            repo.create_document(
                document_id=parent_doc_id,
                content_hash=content_hash,
                storage_path=str(dest_path),
                file_size_bytes=file_size,
                file_extension=ext,
                total_documents_parsed=len(docs),
                total_chunks=len(chunks),
                chunk_size=settings.chunk_size,
                chunk_overlap=settings.chunk_overlap,
                embedding_model=settings.local_embedding_model,
            )

            # Associate document with user
            repo.associate_user_document(
                user_id=job.user_id,
                document_id=parent_doc_id,
                display_filename=job.filename,
            )

            job.document_id = parent_doc_id
            job.chunks_indexed = len(chunks)
            job.status = "completed"
            job.progress = 1.0
            job.completed_at = time.time()
            logger.info(
                f"Ingestion job {job_id} completed: {len(chunks)} chunks indexed for {job.filename}"
            )
        except Exception as e:
            job.status = "failed"
            job.error = str(e)
            job.completed_at = time.time()
            logger.error(f"Ingestion job {job_id} failed: {e}", exc_info=True)
