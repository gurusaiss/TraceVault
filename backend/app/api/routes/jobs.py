from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.models import Document, ProcessingJob, User
from app.schemas.schemas import JobResponse

router = APIRouter(prefix="/jobs", tags=["Processing Monitor"])


@router.get("", response_model=list[JobResponse])
def list_jobs(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(ProcessingJob, Document.filename)
        .join(Document, ProcessingJob.document_id == Document.id)
        .order_by(ProcessingJob.created_at.desc())
        .limit(100)
        .all()
    )
    return [
        JobResponse(
            id=j.id,
            document_id=j.document_id,
            filename=fn,
            status=j.status,
            stage=j.stage,
            progress_pct=j.progress_pct,
            pages_processed=j.pages_processed,
            total_pages=j.total_pages,
            ocr_pages=j.ocr_pages,
            error_message=j.error_message,
            started_at=j.started_at,
            finished_at=j.finished_at,
            duration_ms=j.duration_ms,
            log_json=j.log_json or [],
            created_at=j.created_at,
        )
        for j, fn in rows
    ]


@router.get("/{job_id}", response_model=JobResponse)
def get_job(
    job_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = (
        db.query(ProcessingJob, Document.filename)
        .join(Document, ProcessingJob.document_id == Document.id)
        .filter(ProcessingJob.id == job_id)
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail="Job not found.")
    j, fn = row
    return JobResponse(
        id=j.id,
        document_id=j.document_id,
        filename=fn,
        status=j.status,
        stage=j.stage,
        progress_pct=j.progress_pct,
        pages_processed=j.pages_processed,
        total_pages=j.total_pages,
        ocr_pages=j.ocr_pages,
        error_message=j.error_message,
        started_at=j.started_at,
        finished_at=j.finished_at,
        duration_ms=j.duration_ms,
        log_json=j.log_json or [],
        created_at=j.created_at,
    )
