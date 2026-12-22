from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.models import (
    Document,
    DocumentChunk,
    DocumentFigure,
    DocumentPage,
    DocumentTable,
    User,
)

router = APIRouter(prefix="/explorer", tags=["Source Explorer"])


@router.get("/documents/{document_id}")
def explore_document(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    doc = db.query(Document).filter(Document.id == document_id).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found.")

    pages = (
        db.query(DocumentPage)
        .filter(DocumentPage.document_id == document_id)
        .order_by(DocumentPage.page_number.asc())
        .all()
    )
    tables = (
        db.query(DocumentTable)
        .filter(DocumentTable.document_id == document_id)
        .order_by(DocumentTable.page_number.asc(), DocumentTable.table_ref.asc())
        .all()
    )
    figures = (
        db.query(DocumentFigure)
        .filter(DocumentFigure.document_id == document_id)
        .order_by(DocumentFigure.page_number.asc(), DocumentFigure.figure_ref.asc())
        .all()
    )
    chunks = (
        db.query(DocumentChunk)
        .filter(DocumentChunk.document_id == document_id)
        .order_by(DocumentChunk.chunk_index.asc())
        .limit(200)
        .all()
    )

    return {
        "document": {
            "id": doc.id,
            "filename": doc.filename,
            "file_ext": doc.file_ext,
            "document_type": doc.document_type,
            "project_code": doc.project_code,
            "drawing_number": doc.drawing_number,
            "revision": doc.revision,
            "page_count": doc.page_count,
            "chunk_count": doc.chunk_count,
            "table_count": doc.table_count,
            "figure_count": doc.figure_count,
            "ocr_used": doc.ocr_used,
            "ocr_pages_count": doc.ocr_pages_count,
            "avg_ocr_confidence": doc.avg_ocr_confidence,
            "detected_tags": doc.detected_tags_json or [],
            "metadata": doc.metadata_json or {},
            "status": doc.status,
            "processing_version": doc.processing_version,
        },
        "pages": [
            {
                "id": p.id,
                "page_number": p.page_number,
                "label": p.label,
                "section_heading": p.section_heading,
                "text_content": p.text_content,
                "extraction_method": p.extraction_method,
                "ocr_confidence": p.ocr_confidence,
                "is_scanned": p.is_scanned,
                "sheet_name": p.sheet_name,
                "slide_number": p.slide_number,
            }
            for p in pages
        ],
        "tables": [
            {
                "id": t.id,
                "page_number": t.page_number,
                "table_ref": t.table_ref,
                "title": t.title,
                "sheet_name": t.sheet_name,
                "cell_range": t.cell_range,
                "headers": t.headers_json or [],
                "rows": t.rows_json or [],
                "formulas": t.formulas_json or [],
                "markdown": t.markdown,
            }
            for t in tables
        ],
        "figures": [
            {
                "id": f.id,
                "page_number": f.page_number,
                "figure_ref": f.figure_ref,
                "mime_type": f.mime_type,
                "width": f.width,
                "height": f.height,
                "caption": f.caption,
                "ocr_text": f.ocr_text,
                "detected_tags": f.detected_tags_json or [],
                "image_url": f"/api/documents/{doc.id}/figures/{f.id}/image",
            }
            for f in figures
        ],
        "chunks": [
            {
                "id": c.id,
                "chunk_index": c.chunk_index,
                "content_type": c.content_type,
                "page_number": c.page_number,
                "section_heading": c.section_heading,
                "sheet_name": c.sheet_name,
                "cell_range": c.cell_range,
                "table_id": c.table_id,
                "extraction_method": c.extraction_method,
                "ocr_confidence": c.ocr_confidence,
                "engineering_tags": c.engineering_tags_json or [],
                "content": c.content,
            }
            for c in chunks
        ],
    }
