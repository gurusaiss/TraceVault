from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import or_, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import get_current_user, log_audit, require_roles
from app.models.models import Document, DocumentFigure, ProcessingJob, User
from app.schemas.schemas import BatchUploadResponse, DocumentResponse, UploadItemResult
from app.services.jobs import enqueue_ingestion
from app.services.storage import (
    FileValidationError,
    classify_document_type,
    compute_sha256,
    delete_from_vault,
    resolve_vault_path,
    save_to_vault,
    validate_upload,
)

router = APIRouter(prefix="/documents", tags=["Documents"])
settings = get_settings()


def _ingest_single_file(
    db: Session,
    user: User,
    filename: str,
    content_type: Optional[str],
    data: bytes,
    project_code: Optional[str] = None,
    document_type: Optional[str] = None,
    drawing_number: Optional[str] = None,
    ip_address: str = "",
) -> UploadItemResult:
    try:
        safe_name, ext, canonical_mime = validate_upload(filename, content_type, data)
    except FileValidationError as exc:
        return UploadItemResult(filename=filename, status="rejected", message=str(exc))

    sha = compute_sha256(data)
    existing = db.query(Document).filter(Document.sha256_hash == sha).first()
    if existing:
        return UploadItemResult(
            filename=safe_name,
            status="duplicate",
            document_id=existing.id,
            message=f"Duplicate of existing document '{existing.filename}' (status: {existing.status}).",
        )

    doc_type = document_type or classify_document_type(safe_name, ext)
    storage_key = save_to_vault(data, ext, subdir="documents")

    doc = Document(
        filename=safe_name,
        storage_key=storage_key,
        file_ext=ext,
        mime_type=canonical_mime,
        file_size_bytes=len(data),
        sha256_hash=sha,
        document_type=doc_type,
        project_code=project_code.strip() if project_code else None,
        drawing_number=drawing_number.strip() if drawing_number else None,
        status="queued",
        uploaded_by=user.id,
    )
    db.add(doc)
    db.flush()

    job = ProcessingJob(
        document_id=doc.id,
        status="queued",
        stage="queued",
        progress_pct=0,
    )
    db.add(job)
    db.commit()
    db.refresh(doc)
    db.refresh(job)

    log_audit(
        db,
        user.id,
        "document.upload",
        "document",
        doc.id,
        {"filename": safe_name, "bytes": len(data), "type": doc_type},
        ip_address,
    )

    enqueue_ingestion(doc.id, job.id, is_reprocess=False)

    return UploadItemResult(
        filename=safe_name,
        status="queued",
        document_id=doc.id,
        job_id=job.id,
        message="Accepted and queued for ingestion.",
    )


@router.post("/upload", response_model=UploadItemResult, status_code=status.HTTP_202_ACCEPTED)
async def upload_single(
    request: Request,
    file: UploadFile = File(...),
    project_code: Optional[str] = Form(default=None),
    document_type: Optional[str] = Form(default=None),
    drawing_number: Optional[str] = Form(default=None),
    current_user: User = Depends(require_roles("admin", "engineer")),
    db: Session = Depends(get_db),
):
    data = await file.read()
    res = _ingest_single_file(
        db=db,
        user=current_user,
        filename=file.filename or "upload",
        content_type=file.content_type,
        data=data,
        project_code=project_code,
        document_type=document_type,
        drawing_number=drawing_number,
        ip_address=request.client.host if request.client else "",
    )
    if res.status == "rejected":
        raise HTTPException(status_code=400, detail=res.message)
    return res


@router.post("/batch-upload", response_model=BatchUploadResponse, status_code=status.HTTP_202_ACCEPTED)
async def upload_batch(
    request: Request,
    files: list[UploadFile] = File(...),
    project_code: Optional[str] = Form(default=None),
    current_user: User = Depends(require_roles("admin", "engineer")),
    db: Session = Depends(get_db),
):
    results: list[UploadItemResult] = []
    accepted = 0
    duplicates = 0
    rejected = 0
    ip = request.client.host if request.client else ""

    for f in files:
        try:
            data = await f.read()
            item = _ingest_single_file(
                db=db,
                user=current_user,
                filename=f.filename or "upload",
                content_type=f.content_type,
                data=data,
                project_code=project_code,
                ip_address=ip,
            )
        except Exception as exc:
            item = UploadItemResult(filename=f.filename or "upload", status="error", message=str(exc))
        results.append(item)
        if item.status == "queued":
            accepted += 1
        elif item.status == "duplicate":
            duplicates += 1
        else:
            rejected += 1

    return BatchUploadResponse(
        accepted=accepted,
        duplicates=duplicates,
        rejected=rejected,
        results=results,
    )


@router.get("", response_model=list[DocumentResponse])
def list_documents(
    q: Optional[str] = Query(default=None),
    document_type: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    project_code: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(Document)
    if q:
        like = f"%{q.strip()}%"
        query = query.filter(
            or_(
                Document.filename.ilike(like),
                Document.drawing_number.ilike(like),
                Document.project_code.ilike(like),
            )
        )
    if document_type:
        query = query.filter(Document.document_type == document_type)
    if status_filter:
        query = query.filter(Document.status == status_filter)
    if project_code:
        query = query.filter(Document.project_code == project_code)

    docs = query.order_by(Document.created_at.desc()).all()
    return [DocumentResponse.model_validate(d) for d in docs]


@router.get("/{document_id}", response_model=DocumentResponse)
def get_document(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    return DocumentResponse.model_validate(doc)


@router.get("/{document_id}/file")
def stream_document_file(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Serve the original engineering document strictly behind authentication (no public URLs)."""
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    path = resolve_vault_path(doc.storage_key)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Stored file not found in vault.")
    return FileResponse(
        path=str(path),
        media_type=doc.mime_type,
        filename=doc.filename,
        headers={"Content-Disposition": f'inline; filename="{doc.filename}"'},
    )


@router.get("/{document_id}/figures/{figure_id}/image")
def stream_figure_image(
    document_id: str,
    figure_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    fig = (
        db.query(DocumentFigure)
        .filter(DocumentFigure.id == figure_id, DocumentFigure.document_id == document_id)
        .first()
    )
    if not fig:
        raise HTTPException(status_code=404, detail="Figure not found.")
    path = resolve_vault_path(fig.storage_key)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Figure file missing.")
    return FileResponse(path=str(path), media_type=fig.mime_type)


@router.post("/{document_id}/reprocess", response_model=UploadItemResult)
def reprocess_document(
    document_id: str,
    request: Request,
    current_user: User = Depends(require_roles("admin", "engineer")),
    db: Session = Depends(get_db),
):
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")
    doc.status = "queued"
    doc.error_message = None
    job = ProcessingJob(document_id=doc.id, status="queued", stage="queued", progress_pct=0)
    db.add(job)
    db.commit()
    db.refresh(job)

    log_audit(db, current_user.id, "document.reprocess", "document", doc.id, {"filename": doc.filename}, request.client.host if request.client else "")
    enqueue_ingestion(doc.id, job.id, is_reprocess=True)
    return UploadItemResult(
        filename=doc.filename,
        status="queued",
        document_id=doc.id,
        job_id=job.id,
        message="Reprocessing queued.",
    )


@router.delete("/{document_id}")
def delete_document(
    document_id: str,
    request: Request,
    current_user: User = Depends(require_roles("admin", "engineer")),
    db: Session = Depends(get_db),
):
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")

    filename = doc.filename
    fig_keys = [f.storage_key for f in doc.figures]
    doc_key = doc.storage_key

    if settings.is_sqlite:
        db.execute(text("DELETE FROM chunks_fts WHERE document_id = :doc_id"), {"doc_id": doc.id})

    db.delete(doc)
    db.commit()

    delete_from_vault(doc_key)
    for fk in fig_keys:
        delete_from_vault(fk)

    log_audit(db, current_user.id, "document.delete", "document", document_id, {"filename": filename}, request.client.host if request.client else "")
    return {"deleted": True, "document_id": document_id, "filename": filename}
