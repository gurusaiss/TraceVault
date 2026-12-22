from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from app.core.config import get_settings
from app.services.ingestion.pipeline import process_document_job

settings = get_settings()
_executor = ThreadPoolExecutor(max_workers=max(1, settings.MAX_WORKERS), thread_name_prefix="engdoc-ingest")


def enqueue_ingestion(document_id: str, job_id: str, is_reprocess: bool = False) -> None:
    _executor.submit(process_document_job, document_id, job_id, is_reprocess)
