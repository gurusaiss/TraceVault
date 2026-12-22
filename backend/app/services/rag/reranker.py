from __future__ import annotations

import re

from app.services.rag.retriever import RetrievedChunk

_WORD_RE = re.compile(r"[a-z0-9][a-z0-9\-_.]{1,}")
_STOP = frozenset(
    {
        "the", "a", "an", "and", "or", "in", "on", "at", "to", "for", "of", "with", "by",
        "from", "is", "are", "was", "were", "what", "which", "where", "when", "who", "how",
        "does", "did", "can", "will", "this", "that", "these", "those", "it", "be", "has", "have",
    }
)


def rerank_chunks(
    query: str,
    candidates: list[RetrievedChunk],
    query_tags: list[str],
    top_k: int = 8,
) -> list[RetrievedChunk]:
    """Multi-signal technical reranker combining RRF score, query-term coverage, exact tag hits,
    heading match, and structured table relevance.
    """
    if not candidates:
        return []

    q_lower = query.lower()
    q_terms = {t for t in _WORD_RE.findall(q_lower) if t not in _STOP and len(t) >= 2}
    upper_tags = {t.upper() for t in query_tags}
    wants_table = any(k in q_lower for k in ("table", "schedule", "specification", "sheet", "formula", "list", "value", "rating", "pressure", "temperature", "flow"))

    scored: list[tuple[float, RetrievedChunk]] = []
    for c in candidates:
        c_lower = c.content.lower()
        heading_lower = (c.section_heading or "").lower()
        c_terms = set(_WORD_RE.findall(c_lower))

        term_coverage = len(q_terms & c_terms) / max(len(q_terms), 1) if q_terms else 0.0
        heading_hits = len(q_terms & set(_WORD_RE.findall(heading_lower))) / max(len(q_terms), 1) if q_terms else 0.0
        exact_phrase_bonus = 0.15 if len(q_lower) >= 6 and q_lower in c_lower else 0.0

        tag_bonus = 0.0
        if upper_tags:
            c_tags = {t.upper() for t in c.engineering_tags}
            matched = sum(1 for t in upper_tags if t in c_tags or t in c.content.upper())
            tag_bonus = 0.30 * (matched / len(upper_tags))

        table_bonus = 0.08 if (wants_table and c.content_type in {"table", "sheet"}) else 0.0
        multi_channel_bonus = 0.06 if len(c.channels) >= 2 else 0.0

        final = (
            0.48 * c.score
            + 0.28 * term_coverage
            + 0.10 * heading_hits
            + exact_phrase_bonus
            + tag_bonus
            + table_bonus
            + multi_channel_bonus
        )
        c.score = round(min(final, 1.0), 4)
        scored.append((final, c))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [c for _, c in scored[:top_k]]
