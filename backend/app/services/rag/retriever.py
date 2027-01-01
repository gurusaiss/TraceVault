from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field
from typing import Optional

import numpy as np
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.models import Document, DocumentChunk
from app.schemas.schemas import SearchFilters
from app.services.ingestion.tag_extractor import extract_engineering_tags
from app.services.rag.embeddings import bytes_to_vec, embed_texts

logger = logging.getLogger(__name__)
settings = get_settings()

_FTS_TERM_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9\-_./]{1,}")


@dataclass
class RetrievedChunk:
    chunk_id: str
    document_id: str
    filename: str
    document_type: str
    project_code: Optional[str]
    drawing_number: Optional[str]
    page_number: int
    section_heading: Optional[str]
    subsection: Optional[str]
    slide_number: Optional[int]
    sheet_name: Optional[str]
    cell_range: Optional[str]
    table_id: Optional[str]
    figure_id: Optional[str]
    content: str
    content_type: str
    extraction_method: str
    ocr_confidence: Optional[float]
    engineering_tags: list[str]
    chunk_index: int
    score: float = 0.0
    bm25_rank: Optional[int] = None
    semantic_rank: Optional[int] = None
    tag_rank: Optional[int] = None
    semantic_sim: float = 0.0
    channels: list[str] = field(default_factory=list)


def _safe_fts_query(query: str) -> str:
    terms = _FTS_TERM_RE.findall(query)
    stopwords = {"the", "and", "for", "with", "what", "where", "when", "which", "who", "how", "are", "was", "were", "does", "from", "that", "this", "have", "has", "into", "about", "there", "please", "tell", "give", "show"}
    filtered = [t for t in terms if t.lower() not in stopwords and len(t) >= 2]
    if not filtered:
        filtered = terms[:6]
    # Quote each term so hyphens/dots in tags like P-101A or ASME-B31.3 don't trigger FTS syntax errors
    escaped = [f'"{t.replace(chr(34), "")}"' for t in filtered[:14]]
    return " OR ".join(escaped)


def _apply_doc_filters(q, filters: Optional[SearchFilters]):
    q = q.filter(Document.status == "indexed")
    if not filters:
        return q
    if filters.document_ids:
        q = q.filter(Document.id.in_(filters.document_ids))
    if filters.document_type:
        q = q.filter(Document.document_type == filters.document_type)
    if filters.project_code:
        q = q.filter(Document.project_code == filters.project_code)
    if filters.drawing_number:
        q = q.filter(Document.drawing_number.ilike(f"%{filters.drawing_number}%"))
    return q


def _to_retrieved(chunk: DocumentChunk, doc: Document) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=chunk.id,
        document_id=doc.id,
        filename=doc.filename,
        document_type=doc.document_type,
        project_code=doc.project_code,
        drawing_number=doc.drawing_number,
        page_number=chunk.page_number,
        section_heading=chunk.section_heading,
        subsection=chunk.subsection,
        slide_number=chunk.slide_number,
        sheet_name=chunk.sheet_name,
        cell_range=chunk.cell_range,
        table_id=chunk.table_id,
        figure_id=chunk.figure_id,
        content=chunk.content,
        content_type=chunk.content_type,
        extraction_method=chunk.extraction_method,
        ocr_confidence=chunk.ocr_confidence,
        engineering_tags=list(chunk.engineering_tags_json or []),
        chunk_index=chunk.chunk_index,
    )


def hybrid_retrieve(
    db: Session,
    query: str,
    top_k: int = 8,
    mode: str = "hybrid",
    filters: Optional[SearchFilters] = None,
) -> tuple[list[RetrievedChunk], list[str]]:
    """Perform hybrid retrieval: FTS5 BM25 + dense cosine similarity + exact engineering-tag match + RRF."""
    query_tags = extract_engineering_tags(query)
    candidate_limit = max(top_k * 5, 30)
    rrf_k = settings.RRF_K

    # Pre-fetch candidate chunks matching metadata filters
    chunk_q = db.query(DocumentChunk, Document).join(Document, DocumentChunk.document_id == Document.id)
    chunk_q = _apply_doc_filters(chunk_q, filters)
    if filters:
        if filters.page_number is not None:
            chunk_q = chunk_q.filter(DocumentChunk.page_number == filters.page_number)
        if filters.section:
            chunk_q = chunk_q.filter(DocumentChunk.section_heading.ilike(f"%{filters.section}%"))

    rows = chunk_q.all()
    if not rows:
        return [], query_tags

    chunk_map: dict[str, RetrievedChunk] = {c.id: _to_retrieved(c, d) for c, d in rows}
    allowed_ids = set(chunk_map.keys())
    chunk_blobs: dict[str, Optional[bytes]] = {c.id: c.embedding_blob for c, _ in rows}

    bm25_order: list[str] = []
    semantic_order: list[str] = []
    tag_order: list[str] = []

    # 1. Keyword BM25 via SQLite FTS5
    if mode in {"hybrid", "keyword"} and settings.is_sqlite:
        fts_q = _safe_fts_query(query)
        if fts_q:
            try:
                fts_res = db.execute(
                    text(
                        """
                        SELECT chunk_id, bm25(chunks_fts, 0.0, 0.0, 1.5, 2.0, 3.5, 1.0) AS rank_score
                        FROM chunks_fts
                        WHERE chunks_fts MATCH :q
                        ORDER BY rank_score ASC
                        LIMIT :lim
                        """
                    ),
                    {"q": fts_q, "lim": candidate_limit * 2},
                ).fetchall()
                for cid, _score in fts_res:
                    if cid in allowed_ids:
                        bm25_order.append(cid)
                        if len(bm25_order) >= candidate_limit:
                            break
            except Exception as exc:
                logger.warning("FTS5 BM25 query fallback: %s", exc)

    # 2. Exact Engineering Tag Match (critical for P-101A, PSV-401, ASME B31.3, DWG-1001)
    if mode in {"hybrid", "keyword"} and query_tags:
        tag_scores: list[tuple[int, str]] = []
        upper_q_tags = set(query_tags)
        for cid, rc in chunk_map.items():
            rc_tags = set(t.upper() for t in rc.engineering_tags)
            content_upper = rc.content.upper()
            hits = sum(2 for qt in upper_q_tags if qt in rc_tags)
            hits += sum(1 for qt in upper_q_tags if qt not in rc_tags and qt in content_upper)
            if hits > 0:
                tag_scores.append((hits, cid))
        tag_scores.sort(key=lambda x: x[0], reverse=True)
        tag_order = [cid for _, cid in tag_scores[:candidate_limit]]

    # 3. Dense Semantic Similarity
    if mode in {"hybrid", "semantic"}:
        q_vecs, _ = embed_texts([query])
        if q_vecs:
            q_vec = q_vecs[0]
            q_dim = q_vec.shape[0]
            sim_scores: list[tuple[float, str]] = []
            for cid, blob in chunk_blobs.items():
                vec = bytes_to_vec(blob)
                if vec is None or vec.shape[0] != q_dim:
                    continue
                sim = float(np.dot(q_vec, vec))
                if sim > 0.02:
                    sim_scores.append((sim, cid))
                    chunk_map[cid].semantic_sim = round(sim, 4)
            sim_scores.sort(key=lambda x: x[0], reverse=True)
            semantic_order = [cid for _, cid in sim_scores[:candidate_limit]]

    # 4. Reciprocal Rank Fusion (RRF)
    fused_scores: dict[str, float] = {}

    for rank, cid in enumerate(bm25_order, start=1):
        fused_scores[cid] = fused_scores.get(cid, 0.0) + (1.25 / (rrf_k + rank))
        chunk_map[cid].bm25_rank = rank
        if "bm25_keyword" not in chunk_map[cid].channels:
            chunk_map[cid].channels.append("bm25_keyword")

    for rank, cid in enumerate(semantic_order, start=1):
        fused_scores[cid] = fused_scores.get(cid, 0.0) + (1.0 / (rrf_k + rank))
        chunk_map[cid].semantic_rank = rank
        if "semantic_vector" not in chunk_map[cid].channels:
            chunk_map[cid].channels.append("semantic_vector")

    for rank, cid in enumerate(tag_order, start=1):
        fused_scores[cid] = fused_scores.get(cid, 0.0) + (1.5 / (rrf_k + rank))
        chunk_map[cid].tag_rank = rank
        if "exact_tag" not in chunk_map[cid].channels:
            chunk_map[cid].channels.append("exact_tag")

    if not fused_scores:
        return [], query_tags

    ranked_ids = sorted(fused_scores.keys(), key=lambda c: fused_scores[c], reverse=True)[:candidate_limit]
    max_raw = max(fused_scores[c] for c in ranked_ids) or 1.0
    results: list[RetrievedChunk] = []
    for cid in ranked_ids:
        rc = chunk_map[cid]
        rc.score = round(fused_scores[cid] / max_raw, 4)
        results.append(rc)

    return results, query_tags


def expand_contextual_neighbors(
    db: Session,
    ranked: list[RetrievedChunk],
    max_total: int = 10,
) -> list[RetrievedChunk]:
    """Pull immediate sibling chunks (same document & page, chunk_index +/- 1) for top matches
    when space remains, preserving surrounding table/section context.
    """
    if not ranked or len(ranked) >= max_total:
        return ranked

    existing_ids = {c.chunk_id for c in ranked}
    expanded = list(ranked)

    for seed in ranked[:2]:
        if len(expanded) >= max_total:
            break
        neighbors = (
            db.query(DocumentChunk, Document)
            .join(Document, DocumentChunk.document_id == Document.id)
            .filter(
                DocumentChunk.document_id == seed.document_id,
                DocumentChunk.page_number == seed.page_number,
                DocumentChunk.chunk_index.in_([seed.chunk_index - 1, seed.chunk_index + 1]),
                Document.status == "indexed",
            )
            .all()
        )
        for ch, doc in neighbors:
            if ch.id in existing_ids:
                continue
            rc = _to_retrieved(ch, doc)
            rc.score = round(seed.score * 0.65, 4)
            rc.channels = ["contextual_neighbor"]
            expanded.append(rc)
            existing_ids.add(ch.id)
            if len(expanded) >= max_total:
                break

    return expanded


_BOILERPLATE_HINTS = (
    "right to information",
    "disclosure to promote",
    "parliament of india",
    "public authorities",
    "this page intentionally left blank",
    "blank page protected by copyright",
    "protected by copyright",
    "attached publication",
    "and whereas",
    "copyright notice",
)

_HIGH_VALUE_SECTION_HINTS = (
    "scope",
    "abstract",
    "summary",
    "executive summary",
    "introduction",
    "overview",
    "foreword",
    "purpose",
    "objective",
    "specification",
    "requirement",
    "chemical composition",
    "grades",
    "classification",
    "design",
    "table 1",
    "conclusion",
)


def retrieve_summary_chunks(
    db: Session,
    filters: Optional[SearchFilters] = None,
    top_k: int = 8,
) -> list[RetrievedChunk]:
    """Select the highest-value representative chunks for summary / 'explain in brief' requests.

    Skips generic legal/RTI boilerplate cover text when richer technical sections exist.
    """
    q = db.query(DocumentChunk, Document).join(Document, DocumentChunk.document_id == Document.id)
    q = _apply_doc_filters(q, filters)
    rows = q.order_by(Document.created_at.desc(), DocumentChunk.page_number.asc(), DocumentChunk.chunk_index.asc()).limit(120).all()
    if not rows:
        return []

    scored: list[tuple[float, RetrievedChunk]] = []
    for c, d in rows:
        rc = _to_retrieved(c, d)
        low = rc.content.lower()
        hdr_low = (rc.section_heading or "").lower()

        # Strongly down-rank generic legal/RTI disclosure boilerplate
        if any(b in low for b in _BOILERPLATE_HINTS):
            score = 0.05
        else:
            score = 0.35
            for kw in _HIGH_VALUE_SECTION_HINTS:
                if kw in hdr_low:
                    score += 0.25
                elif kw in low[:400]:
                    score += 0.14
            if rc.content_type == "table":
                score += 0.18
            if rc.engineering_tags:
                score += 0.10
            # Gentle preference for earlier core pages without drowning out technical pages
            if 1 <= rc.page_number <= 10:
                score += 0.12
            if len(rc.content.strip()) < 80:
                score -= 0.15

        rc.score = round(min(max(score, 0.05), 1.0), 4)
        rc.channels = ["document_overview"]
        scored.append((rc.score, rc))

    scored.sort(key=lambda x: x[0], reverse=True)

    # Ensure diversity across pages (avoid 5 chunks from the exact same page if others exist)
    picked: list[RetrievedChunk] = []
    page_counts: dict[tuple[str, int], int] = {}
    for _, rc in scored:
        key = (rc.document_id, rc.page_number)
        if page_counts.get(key, 0) >= 2:
            continue
        picked.append(rc)
        page_counts[key] = page_counts.get(key, 0) + 1
        if len(picked) >= top_k:
            break

    # Sort final summary sources by document and reading order (page_number, chunk_index)
    picked.sort(key=lambda c: (c.filename, c.page_number, c.chunk_index))
    return picked


