from __future__ import annotations

import logging
import time
from datetime import datetime, timezone
from typing import Callable, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.models.models import (
    Document,
    DocumentChunk,
    DocumentFigure,
    DocumentPage,
    DocumentTable,
    ProcessingJob,
)
from app.services.ingestion.chunker import build_chunks
from app.services.ingestion.drawing_parser import parse_engineering_drawing
from app.services.ingestion.office_parser import (
    parse_docx,
    parse_pptx,
    parse_text_or_csv,
    parse_xlsx,
)
from app.services.ingestion.pdf_parser import parse_pdf
from app.services.ingestion.tag_extractor import (
    extract_drawing_number,
    extract_engineering_tags,
    extract_revision,
    merge_tags,
)
from app.services.rag.embeddings import embed_texts, vec_to_bytes
from app.services.storage import delete_from_vault, resolve_vault_path, save_to_vault

logger = logging.getLogger(__name__)
settings = get_settings()


def _cleanup_document_artifacts(db: Session, doc: Document) -> None:
    """Remove previously extracted pages, chunks, tables, figures, and FTS5 entries for incremental re-index."""
    old_figs = db.query(DocumentFigure).filter(DocumentFigure.document_id == doc.id).all()
    for f in old_figs:
        delete_from_vault(f.storage_key)

    if settings.is_sqlite:
        db.execute(text("DELETE FROM chunks_fts WHERE document_id = :doc_id"), {"doc_id": doc.id})

    db.query(DocumentChunk).filter(DocumentChunk.document_id == doc.id).delete(synchronize_session=False)
    db.query(DocumentTable).filter(DocumentTable.document_id == doc.id).delete(synchronize_session=False)
    db.query(DocumentFigure).filter(DocumentFigure.document_id == doc.id).delete(synchronize_session=False)
    db.query(DocumentPage).filter(DocumentPage.document_id == doc.id).delete(synchronize_session=False)
    db.flush()


def _append_log(job: ProcessingJob, message: str) -> None:
    logs = list(job.log_json or [])
    logs.append({"ts": datetime.now(timezone.utc).isoformat(), "msg": message})
    job.log_json = logs[-80:]


def process_document_job(document_id: str, job_id: str, is_reprocess: bool = False) -> None:
    """Execute end-to-end ingestion, OCR, extraction, chunking, embedding, and dual indexing."""
    start = time.perf_counter()
    db = SessionLocal()

    try:
        doc = db.query(Document).filter(Document.id == document_id).first()
        job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
        if not doc or not job:
            logger.error("Document or job not found: doc=%s job=%s", document_id, job_id)
            return

        doc.status = "processing"
        doc.error_message = None
        if is_reprocess:
            doc.processing_version = (doc.processing_version or 1) + 1

        job.status = "processing"
        job.stage = "validating"
        job.progress_pct = 5
        job.started_at = datetime.now(timezone.utc)
        _append_log(job, f"Starting ingestion (v{doc.processing_version}) for '{doc.filename}'")
        db.commit()

        file_path = resolve_vault_path(doc.storage_key)
        if not file_path.exists():
            raise FileNotFoundError(f"Stored file missing from vault: {doc.storage_key}")

        if is_reprocess:
            _cleanup_document_artifacts(db, doc)
            _append_log(job, "Cleared previous index entries for incremental reprocess.")
            db.commit()

        # Stage 2: Format-specific extraction (+ selective OCR)
        job.stage = "extracting"
        job.progress_pct = 15
        _append_log(job, f"Routing '{doc.file_ext}' ({doc.document_type}) to dedicated parser.")
        db.commit()

        def _progress(done: int, total: int, ocr_pages: int, msg: str) -> None:
            job.pages_processed = done
            job.total_pages = total
            job.ocr_pages = ocr_pages
            pct = 15 + int((done / max(total, 1)) * 45)
            job.progress_pct = min(pct, 60)
            if ocr_pages > 0:
                job.stage = "ocr_and_extracting"
            db.commit()

        ext = doc.file_ext.lower()
        if ext == ".pdf":
            parsed = parse_pdf(file_path, document_type=doc.document_type, progress_cb=_progress)
        elif ext == ".docx":
            parsed = parse_docx(file_path, progress_cb=_progress)
        elif ext in {".xlsx", ".xlsm"}:
            parsed = parse_xlsx(file_path, progress_cb=_progress)
        elif ext == ".pptx":
            parsed = parse_pptx(file_path, progress_cb=_progress)
        elif ext in {".png", ".jpg", ".jpeg", ".tif", ".tiff"}:
            parsed = parse_engineering_drawing(file_path, progress_cb=_progress)
        elif ext in {".txt", ".csv", ".md"}:
            parsed = parse_text_or_csv(file_path, ext)
        else:
            raise ValueError(f"Unsupported extension in pipeline: {ext}")

        # Persist pages
        page_id_by_num: dict[int, str] = {}
        all_text_for_meta: list[str] = []
        for p in parsed.pages:
            page_row = DocumentPage(
                document_id=doc.id,
                page_number=p.page_number,
                label=p.label,
                section_heading=p.section_heading,
                text_content=p.text_content,
                extraction_method=p.extraction_method,
                ocr_confidence=p.ocr_confidence,
                is_scanned=p.is_scanned,
                width=p.width,
                height=p.height,
                sheet_name=p.sheet_name,
                slide_number=p.slide_number,
            )
            db.add(page_row)
            db.flush()
            page_id_by_num[p.page_number] = page_row.id
            if len(all_text_for_meta) < 5:
                all_text_for_meta.append(p.text_content[:2500])

        # Persist tables
        for t in parsed.tables:
            db.add(
                DocumentTable(
                    document_id=doc.id,
                    page_number=t.page_number,
                    table_ref=t.table_ref,
                    title=t.title,
                    sheet_name=t.sheet_name,
                    cell_range=t.cell_range,
                    headers_json=t.headers,
                    rows_json=t.rows,
                    formulas_json=t.formulas,
                    markdown=t.markdown,
                )
            )

        # Persist figures in vault
        for fig in parsed.figures:
            fig_key = save_to_vault(fig.image_bytes, fig.ext, subdir="figures")
            db.add(
                DocumentFigure(
                    document_id=doc.id,
                    page_number=fig.page_number,
                    figure_ref=fig.figure_ref,
                    storage_key=fig_key,
                    mime_type=fig.mime_type,
                    width=fig.width,
                    height=fig.height,
                    caption=fig.caption,
                    ocr_text=fig.ocr_text,
                    detected_tags_json=fig.detected_tags,
                )
            )

        db.commit()

        # Stage 3: Structure-aware chunking
        job.stage = "chunking"
        job.progress_pct = 68
        _append_log(
            job,
            f"Extracted {len(parsed.pages)} pages, {len(parsed.tables)} tables, "
            f"{len(parsed.figures)} figures (OCR pages: {parsed.ocr_pages_count}). Chunking...",
        )
        db.commit()

        chunk_drafts = build_chunks(parsed, document_type=doc.document_type)

        # Stage 4: Embedding generation
        job.stage = "embedding"
        job.progress_pct = 78
        _append_log(job, f"Generating embeddings for {len(chunk_drafts)} chunks...")
        db.commit()

        chunk_texts = [
            f"{doc.filename} {c.section_heading or ''} {' '.join(c.engineering_tags)}\n{c.content}"
            for c in chunk_drafts
        ]
        vectors, emb_model = embed_texts(chunk_texts)

        # Stage 5: Dual Indexing (Relational + Dense Blob + SQLite FTS5 BM25)
        job.stage = "indexing"
        job.progress_pct = 90
        _append_log(job, f"Indexing chunks into knowledge base ({emb_model})...")
        db.commit()

        doc_tags = merge_tags([c.engineering_tags for c in chunk_drafts])
        fts_rows: list[dict[str, str]] = []

        for draft, vec in zip(chunk_drafts, vectors):
            chunk_row = DocumentChunk(
                document_id=doc.id,
                page_id=page_id_by_num.get(draft.page_number),
                chunk_index=draft.chunk_index,
                content=draft.content,
                content_type=draft.content_type,
                page_number=draft.page_number,
                section_heading=draft.section_heading,
                subsection=draft.subsection,
                slide_number=draft.slide_number,
                sheet_name=draft.sheet_name,
                cell_range=draft.cell_range,
                table_id=draft.table_id,
                figure_id=draft.figure_id,
                extraction_method=draft.extraction_method,
                processing_version=doc.processing_version,
                ocr_confidence=draft.ocr_confidence,
                engineering_tags_json=draft.engineering_tags,
                token_estimate=draft.token_estimate,
                embedding_blob=vec_to_bytes(vec),
                embedding_model=emb_model,
            )
            db.add(chunk_row)
            db.flush()
            fts_rows.append(
                {
                    "chunk_id": chunk_row.id,
                    "document_id": doc.id,
                    "filename": doc.filename,
                    "section_heading": draft.section_heading or "",
                    "engineering_tags": " ".join(draft.engineering_tags),
                    "content": draft.content,
                }
            )

        if settings.is_sqlite and fts_rows:
            db.execute(
                text(
                    """
                    INSERT INTO chunks_fts (chunk_id, document_id, filename, section_heading, engineering_tags, content)
                    VALUES (:chunk_id, :document_id, :filename, :section_heading, :engineering_tags, :content)
                    """
                ),
                fts_rows,
            )

        combined_head = "\n".join(all_text_for_meta)
        doc.drawing_number = doc.drawing_number or extract_drawing_number(combined_head, doc.filename)
        doc.revision = doc.revision or extract_revision(combined_head, doc.filename)
        doc.page_count = len(parsed.pages)
        doc.chunk_count = len(chunk_drafts)
        doc.table_count = len(parsed.tables)
        doc.figure_count = len(parsed.figures)
        doc.ocr_used = parsed.ocr_pages_count > 0
        doc.ocr_pages_count = parsed.ocr_pages_count
        doc.avg_ocr_confidence = parsed.avg_ocr_confidence
        doc.detected_tags_json = doc_tags
        doc.metadata_json = {**parsed.metadata, "embedding_model": emb_model}
        doc.status = "indexed"

        elapsed_ms = int((time.perf_counter() - start) * 1000)
        job.status = "completed"
        job.stage = "completed"
        job.progress_pct = 100
        job.pages_processed = len(parsed.pages)
        job.total_pages = len(parsed.pages)
        job.ocr_pages = parsed.ocr_pages_count
        job.finished_at = datetime.now(timezone.utc)
        job.duration_ms = elapsed_ms
        _append_log(job, f"Completed indexing in {elapsed_ms} ms ({len(chunk_drafts)} chunks).")
        db.commit()

    except Exception as exc:
        logger.exception("Ingestion failed for document %s: %s", document_id, exc)
        db.rollback()
        try:
            doc = db.query(Document).filter(Document.id == document_id).first()
            job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
            elapsed_ms = int((time.perf_counter() - start) * 1000)
            if doc:
                doc.status = "failed"
                doc.error_message = str(exc)[:1000]
            if job:
                job.status = "failed"
                job.stage = "failed"
                job.error_message = str(exc)[:1000]
                job.finished_at = datetime.now(timezone.utc)
                job.duration_ms = elapsed_ms
                _append_log(job, f"ERROR: {exc}")
            db.commit()
        except Exception:
            pass
    finally:
        db.close()
