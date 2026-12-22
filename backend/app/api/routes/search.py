from __future__ import annotations

import time

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.models import User
from app.schemas.schemas import SearchRequest
from app.services.rag.reranker import rerank_chunks
from app.services.rag.retriever import hybrid_retrieve

router = APIRouter(prefix="/search", tags=["Search"])


@router.post("")
def search_knowledge_base(
    payload: SearchRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    start = time.perf_counter()
    candidates, query_tags = hybrid_retrieve(
        db=db,
        query=payload.query,
        top_k=payload.top_k,
        mode=payload.mode,
        filters=payload.filters,
    )
    ranked = rerank_chunks(payload.query, candidates, query_tags, top_k=payload.top_k)
    latency_ms = int((time.perf_counter() - start) * 1000)

    return {
        "query": payload.query,
        "mode": payload.mode,
        "query_tags_detected": query_tags,
        "latency_ms": latency_ms,
        "total_results": len(ranked),
        "results": [
            {
                "chunk_id": c.chunk_id,
                "document_id": c.document_id,
                "filename": c.filename,
                "document_type": c.document_type,
                "project_code": c.project_code,
                "drawing_number": c.drawing_number,
                "page_number": c.page_number,
                "section_heading": c.section_heading,
                "sheet_name": c.sheet_name,
                "cell_range": c.cell_range,
                "slide_number": c.slide_number,
                "table_id": c.table_id,
                "content_type": c.content_type,
                "extraction_method": c.extraction_method,
                "ocr_confidence": c.ocr_confidence,
                "engineering_tags": c.engineering_tags,
                "content": c.content,
                "relevance_score": c.score,
                "retrieval_channels": c.channels,
            }
            for c in ranked
        ],
    }
