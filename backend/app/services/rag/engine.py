from __future__ import annotations

import time
from typing import Optional

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.schemas.schemas import SearchFilters, StructuredAnswer
from app.services.rag.generator import generate_grounded_answer
from app.services.rag.guardrails import (
    OFF_TOPIC_MESSAGE,
    is_off_topic_or_personal,
    is_summary_intent,
)
from app.services.rag.reranker import rerank_chunks
from app.services.rag.retriever import (
    expand_contextual_neighbors,
    hybrid_retrieve,
    retrieve_summary_chunks,
)
from app.services.rag.validator import build_verified_citations, detect_numeric_conflicts

settings = get_settings()


def answer_question(
    db: Session,
    question: str,
    top_k: int = 8,
    filters: Optional[SearchFilters] = None,
    history: Optional[list[dict[str, str]]] = None,
) -> StructuredAnswer:
    """End-to-end grounded engineering QA pipeline with zero-cost off-topic guardrail."""
    start = time.perf_counter()

    # 1. Zero-cost pre-LLM guardrail: block personal, emotional, casual chat, and off-topic misuse
    if is_off_topic_or_personal(question):
        return StructuredAnswer(
            answer=OFF_TOPIC_MESSAGE,
            supporting_evidence=[],
            citations=[],
            evidence_status="Not found / insufficient evidence",
            limitations=[
                "Off-topic or personal message blocked before calling the AI model (no AI credits used)."
            ],
            conflicts_detected=[],
            provider_mode="guardrail:off-topic-blocked",
            retrieval_mode="none (blocked pre-retrieval)",
            latency_ms=int((time.perf_counter() - start) * 1000),
            query_tags_detected=[],
        )

    summary_mode = is_summary_intent(question)

    # 2. Retrieval: dedicated overview selection for summary/brief queries, hybrid otherwise
    if summary_mode:
        query_tags: list[str] = []
        active_chunks = retrieve_summary_chunks(db=db, filters=filters, top_k=min(top_k, 8))
        if not active_chunks:
            return StructuredAnswer(
                answer="No uploaded documents are ready yet. Please upload a file first so I can explain it.",
                supporting_evidence=[],
                citations=[],
                evidence_status="Not found / insufficient evidence",
                limitations=[],
                conflicts_detected=[],
                provider_mode="guardrail:no-documents",
                retrieval_mode="document_overview",
                latency_ms=int((time.perf_counter() - start) * 1000),
                query_tags_detected=[],
            )
        raw, provider_mode = generate_grounded_answer(
            question, active_chunks, query_tags, is_summary=True, history=history
        )
        evidence_list = raw.get("supporting_evidence") or []
        citations = build_verified_citations(active_chunks, evidence_list)
        conflicts: list[str] = []
        retrieval_mode = "document_overview (representative sections)"
    else:
        candidates, query_tags = hybrid_retrieve(
            db=db,
            query=question,
            top_k=top_k,
            mode="hybrid",
            filters=filters,
        )
        ranked = rerank_chunks(question, candidates, query_tags, top_k=top_k)

        # Filter out ultra-weak hits so off-topic/unmatched questions NEVER waste LLM credits
        strong = [c for c in ranked if c.score >= settings.MIN_EVIDENCE_SCORE]
        if not strong:
            return StructuredAnswer(
                answer=(
                    f"{OFF_TOPIC_MESSAGE} "
                    "I could not find relevant information for this question in your uploaded files."
                ),
                supporting_evidence=[],
                citations=[],
                evidence_status="Not found / insufficient evidence",
                limitations=[
                    "No matching content was found in your files, so the AI model was not called."
                ],
                conflicts_detected=[],
                provider_mode="guardrail:insufficient-evidence",
                retrieval_mode="hybrid (BM25 + Dense Vector + Exact Tag + RRF + Rerank)",
                latency_ms=int((time.perf_counter() - start) * 1000),
                query_tags_detected=query_tags,
            )

        active_chunks = expand_contextual_neighbors(db, strong, max_total=min(top_k + 2, 12))
        raw, provider_mode = generate_grounded_answer(
            question, active_chunks, query_tags, is_summary=False, history=history
        )
        evidence_list = raw.get("supporting_evidence") or []
        citations = build_verified_citations(active_chunks, evidence_list)
        conflicts = detect_numeric_conflicts(active_chunks, query_tags)
        retrieval_mode = "hybrid (BM25 + Dense Vector + Exact Tag + RRF + Rerank)"

    limitations = list(raw.get("limitations") or [])

    if any(c.ocr_confidence is not None and c.ocr_confidence < 0.78 for c in active_chunks):
        limitations.append(
            "One or more cited pages are scanned documents. Double-check critical numbers on the original page."
        )
    if any(c.document_type in {"pid_drawing", "pfd_drawing", "engineering_drawing"} for c in active_chunks):
        limitations.append(
            "This answer includes engineering drawings. Check the original drawing to confirm lines and connections."
        )
    if conflicts:
        limitations.extend(conflicts)

    status = str(raw.get("evidence_status") or "Explicitly documented")
    if conflicts and status not in {"Not found / insufficient evidence"}:
        status = "Conflicting information"

    latency_ms = int((time.perf_counter() - start) * 1000)

    return StructuredAnswer(
        answer=str(raw.get("answer", "")),
        supporting_evidence=evidence_list,
        citations=citations,
        evidence_status=status,
        limitations=limitations,
        conflicts_detected=conflicts,
        provider_mode=provider_mode,
        retrieval_mode=retrieval_mode,
        latency_ms=latency_ms,
        query_tags_detected=query_tags,
    )
