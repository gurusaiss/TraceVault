from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.models import (
    AuditLog,
    Conversation,
    Document,
    DocumentChunk,
    DocumentFigure,
    DocumentTable,
    ProcessingJob,
    User,
)

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/stats")
def dashboard_stats(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    total_docs = db.query(func.count(Document.id)).scalar() or 0
    indexed_docs = db.query(func.count(Document.id)).filter(Document.status == "indexed").scalar() or 0
    processing_docs = (
        db.query(func.count(Document.id)).filter(Document.status.in_(["queued", "processing"])).scalar() or 0
    )
    failed_docs = db.query(func.count(Document.id)).filter(Document.status == "failed").scalar() or 0

    total_pages = db.query(func.coalesce(func.sum(Document.page_count), 0)).scalar() or 0
    total_chunks = db.query(func.count(DocumentChunk.id)).scalar() or 0
    total_tables = db.query(func.count(DocumentTable.id)).scalar() or 0
    total_figures = db.query(func.count(DocumentFigure.id)).scalar() or 0
    ocr_pages = db.query(func.coalesce(func.sum(Document.ocr_pages_count), 0)).scalar() or 0
    total_bytes = db.query(func.coalesce(func.sum(Document.file_size_bytes), 0)).scalar() or 0
    total_queries = db.query(func.count(Conversation.id)).scalar() or 0

    avg_dur = (
        db.query(func.avg(ProcessingJob.duration_ms))
        .filter(ProcessingJob.status == "completed", ProcessingJob.duration_ms.isnot(None))
        .scalar()
    )

    by_type_rows = (
        db.query(Document.document_type, func.count(Document.id))
        .group_by(Document.document_type)
        .all()
    )
    by_type = {t: c for t, c in by_type_rows}

    recent_logs = (
        db.query(AuditLog)
        .order_by(AuditLog.created_at.desc())
        .limit(12)
        .all()
    )

    kb_health = "healthy" if failed_docs == 0 else ("degraded" if indexed_docs > 0 else "error")

    return {
        "kpis": {
            "total_documents": int(total_docs),
            "indexed_documents": int(indexed_docs),
            "processing_documents": int(processing_docs),
            "failed_documents": int(failed_docs),
            "total_pages": int(total_pages),
            "total_chunks": int(total_chunks),
            "total_tables": int(total_tables),
            "total_figures": int(total_figures),
            "ocr_pages": int(ocr_pages),
            "storage_mb": round(float(total_bytes) / (1024 * 1024), 2),
            "total_conversations": int(total_queries),
            "avg_processing_ms": int(avg_dur) if avg_dur else 0,
        },
        "kb_status": kb_health,
        "documents_by_type": by_type,
        "recent_activity": [
            {
                "id": a.id,
                "action": a.action,
                "resource_type": a.resource_type,
                "resource_id": a.resource_id,
                "detail": a.detail_json or {},
                "created_at": a.created_at.isoformat(),
            }
            for a in recent_logs
        ],
    }
