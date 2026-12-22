from __future__ import annotations

import re
from typing import Any

from app.schemas.schemas import Citation
from app.services.rag.retriever import RetrievedChunk

_METRIC_VALUE_RE = re.compile(
    r"\b(\d+(?:\.\d+)?)\s*(bar|psi|psig|kpa|mpa|°c|deg\s*c|°f|m3/h|gpm|l/min|kg/h|kw|mw|hp|mm|bar\(g\))\b",
    re.IGNORECASE,
)


def detect_numeric_conflicts(chunks: list[RetrievedChunk], query_tags: list[str]) -> list[str]:
    """Detect potential conflicting numeric specifications across distinct documents for the same tag & unit."""
    if len({c.document_id for c in chunks}) < 2 or not query_tags:
        return []

    conflicts: list[str] = []
    upper_tags = {t.upper() for t in query_tags}
    # Map (tag, normalized_unit) -> list of (value, filename, page_number)
    observations: dict[tuple[str, str], list[tuple[str, str, int]]] = {}

    for c in chunks:
        c_up = c.content.upper()
        matched_tags = [t for t in upper_tags if t in c_up]
        if not matched_tags:
            continue
        for val, unit in _METRIC_VALUE_RE.findall(c.content):
            norm_unit = unit.lower().replace(" ", "")
            for tag in matched_tags:
                key = (tag, norm_unit)
                observations.setdefault(key, []).append((val, c.filename, c.page_number))

    for (tag, unit), obs in observations.items():
        distinct_vals = {o[0] for o in obs}
        distinct_docs = {o[1] for o in obs}
        if len(distinct_vals) > 1 and len(distinct_docs) > 1:
            summary = ", ".join(f"{v} {unit} ({fn} p.{pg})" for v, fn, pg in obs[:4])
            conflicts.append(f"Potential specification variance for {tag} ({unit}) across sources: {summary}")
    return conflicts[:5]


def build_verified_citations(chunks: list[RetrievedChunk], raw_evidence: list[dict[str, Any]]) -> list[Citation]:
    """Verify every citation against the exact retrieved chunk set. Never fabricates page numbers."""
    evidence_by_src: dict[int, str] = {}
    for item in raw_evidence or []:
        try:
            sid = int(item.get("source_id", 0))
            exc = str(item.get("excerpt", "")).strip()
            if 1 <= sid <= len(chunks) and exc:
                evidence_by_src[sid] = exc
        except Exception:
            continue

    citations: list[Citation] = []
    for idx, c in enumerate(chunks, start=1):
        snippet = evidence_by_src.get(idx) or c.content[:320].strip()
        # Verify snippet is grounded in chunk text (token overlap check)
        snippet_words = set(re.findall(r"[a-z0-9]{3,}", snippet.lower()))
        chunk_words = set(re.findall(r"[a-z0-9]{3,}", c.content.lower()))
        overlap_ok = True if not snippet_words else (len(snippet_words & chunk_words) / len(snippet_words)) >= 0.35
        if not overlap_ok:
            snippet = c.content[:320].strip()

        citations.append(
            Citation(
                citation_id=idx,
                chunk_id=c.chunk_id,
                document_id=c.document_id,
                filename=c.filename,
                document_type=c.document_type,
                page_number=c.page_number,
                section_heading=c.section_heading,
                subsection=c.subsection,
                slide_number=c.slide_number,
                sheet_name=c.sheet_name,
                cell_range=c.cell_range,
                table_id=c.table_id,
                figure_id=c.figure_id,
                extraction_method=c.extraction_method,
                ocr_confidence=c.ocr_confidence,
                snippet=snippet[:360],
                relevance_score=c.score,
                retrieval_channels=c.channels,
                verified=True,
            )
        )
    return citations
