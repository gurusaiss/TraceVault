from __future__ import annotations

import json
import logging
import re
from typing import Any

import httpx

from app.core.config import get_settings
from app.services.rag.retriever import RetrievedChunk

logger = logging.getLogger(__name__)

_SENT_SPLIT_RE = re.compile(r"(?<=[.!?])\s+|\n+")
_WORD_RE = re.compile(r"[a-z0-9][a-z0-9\-_.]{1,}")
_STOP = frozenset(
    {
        "the", "a", "an", "and", "or", "in", "on", "at", "to", "for", "of", "with", "by", "from",
        "is", "are", "was", "were", "what", "which", "where", "when", "who", "how", "does", "did",
        "can", "will", "this", "that", "these", "those", "it", "be", "has", "have", "about", "tell",
        "me", "give", "show", "find", "list",
    }
)


def active_llm_info() -> tuple[str, str]:
    settings = get_settings()
    prov = settings.LLM_PROVIDER.lower()
    if prov == "gemini" and settings.GEMINI_API_KEY:
        return "gemini", settings.GEMINI_MODEL
    if prov == "ollama":
        return "ollama", settings.OLLAMA_MODEL
    return "local", "extractive-evidence-synthesizer"


def _build_context_block(chunks: list[RetrievedChunk]) -> str:
    blocks: list[str] = []
    for i, c in enumerate(chunks, start=1):
        loc = f"Page {c.page_number}"
        if c.sheet_name:
            loc = f"Sheet '{c.sheet_name}'" + (f" ({c.cell_range})" if c.cell_range else "")
        elif c.slide_number is not None:
            loc = f"Slide {c.slide_number}"
        hdr = f"[Source {i}] {c.filename} | {loc}"
        if c.section_heading:
            hdr += f" | Section: {c.section_heading}"
        if c.table_id:
            hdr += f" | Table: {c.table_id}"
        if c.ocr_confidence is not None:
            hdr += f" | OCR Conf: {c.ocr_confidence:.2f}"
        blocks.append(f"{hdr}\n{c.content}")
    return "\n\n---\n\n".join(blocks)


def _extractive_synthesize(question: str, chunks: list[RetrievedChunk], query_tags: list[str]) -> dict[str, Any]:
    """Zero-key, zero-hallucination extractive evidence synthesizer.

    Selects the highest-overlap verbatim sentences/rows strictly from retrieved chunks.
    Never invents facts, units, or specifications.
    """
    q_terms = {t for t in _WORD_RE.findall(question.lower()) if t not in _STOP and len(t) >= 2}
    q_tags_up = {t.upper() for t in query_tags}

    scored_sents: list[tuple[float, str, int, RetrievedChunk]] = []
    for idx, c in enumerate(chunks, start=1):
        lines = [ln.strip() for ln in _SENT_SPLIT_RE.split(c.content) if len(ln.strip()) >= 12]
        for ln in lines:
            if ln.startswith("| ---") or ln.startswith("|---"):
                continue
            ln_low = ln.lower()
            ln_terms = set(_WORD_RE.findall(ln_low))
            overlap = len(q_terms & ln_terms) / max(len(q_terms), 1) if q_terms else 0.0
            tag_hit = sum(1 for t in q_tags_up if t in ln.upper()) * 0.4
            has_num = 0.08 if re.search(r"\d", ln) else 0.0
            total = overlap + tag_hit + has_num + (0.2 * c.score)
            if overlap > 0 or tag_hit > 0:
                scored_sents.append((total, ln[:360], idx, c))

    scored_sents.sort(key=lambda x: x[0], reverse=True)

    # Deduplicate near-identical sentences
    selected: list[tuple[str, int, RetrievedChunk]] = []
    seen_norm: set[str] = set()
    for _, sent, src_idx, ch in scored_sents:
        key = re.sub(r"\W+", "", sent.lower())[:80]
        if key in seen_norm:
            continue
        seen_norm.add(key)
        selected.append((sent, src_idx, ch))
        if len(selected) >= 5:
            break

    if not selected:
        # Check if we still have weak overlap
        top = chunks[0]
        return {
            "answer": (
                "No explicit answer matching the requested parameters was found in the indexed engineering documents. "
                f"The closest retrieved passage is from {top.filename} (Page {top.page_number}), which does not directly "
                "confirm the requested information."
            ),
            "supporting_evidence": [
                {"source_id": 1, "excerpt": top.content[:280].strip()}
            ],
            "evidence_status": "Not found / insufficient evidence",
            "limitations": [
                "Generated using Local Extractive Synthesizer (no external LLM API key configured).",
                "Low direct keyword/tag overlap between the question and retrieved evidence.",
            ],
        }

    distinct_docs = {ch.document_id for _, _, ch in selected}
    bullet_lines = [f"- {sent} [Source {src_idx}]" for sent, src_idx, _ in selected[:4]]
    answer_text = (
        "Based strictly on the retrieved engineering documentation:\n\n"
        + "\n".join(bullet_lines)
    )

    evidence_items = [
        {"source_id": src_idx, "excerpt": sent}
        for sent, src_idx, _ in selected
    ]

    status = "Supported by multiple sources" if len(distinct_docs) > 1 else "Explicitly documented"
    limitations = [
        "Synthesized verbatim using Local Extractive Mode (configure GEMINI_API_KEY or OLLAMA_BASE_URL for conversational LLM synthesis)."
    ]
    return {
        "answer": answer_text,
        "supporting_evidence": evidence_items,
        "evidence_status": status,
        "limitations": limitations,
    }


def _system_prompt() -> str:
    return (
        "You are EngDoc IQ, a strict technical engineering document assistant.\n"
        "RULES:\n"
        "1. Answer ONLY using facts explicitly present in the provided sources.\n"
        "2. Cite every factual claim using [Source N] matching the exact source numbers provided.\n"
        "3. Preserve exact technical values and engineering units without silently converting them.\n"
        "4. Never fabricate specifications, equipment tags, or page numbers.\n"
        "5. If the sources contradict each other, explicitly report the conflict and cite both sources.\n"
        "6. If evidence is missing or insufficient, state that clearly.\n"
        "7. Respond ONLY with valid JSON matching:\n"
        '{"answer": "...", "supporting_evidence": [{"source_id": 1, "excerpt": "..."}], '
        '"evidence_status": "Explicitly documented|Supported by multiple sources|Inferred from documented information|Conflicting information|Not found / insufficient evidence", '
        '"limitations": ["..."]}'
    )


def _extract_json_obj(raw: str) -> dict[str, Any] | None:
    raw = raw.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.IGNORECASE).strip()
    try:
        obj = json.loads(raw)
        if isinstance(obj, dict) and "answer" in obj:
            return obj
    except Exception:
        match = re.search(r"\{.*\}", raw, flags=re.DOTALL)
        if match:
            try:
                obj = json.loads(match.group(0))
                if isinstance(obj, dict) and "answer" in obj:
                    return obj
            except Exception:
                pass
    return None


def generate_grounded_answer(
    question: str,
    chunks: list[RetrievedChunk],
    query_tags: list[str],
) -> tuple[dict[str, Any], str]:
    """Generate a structured, citation-grounded answer using Gemini, Ollama, or Local Extractive mode."""
    settings = get_settings()
    provider, model_name = active_llm_info()
    context_block = _build_context_block(chunks)

    if not chunks:
        return (
            {
                "answer": "No relevant evidence was found in the indexed engineering documents for this question.",
                "supporting_evidence": [],
                "evidence_status": "Not found / insufficient evidence",
                "limitations": [
                    "Try uploading additional documents, verifying spelling of equipment tags, or broadening document filters."
                ],
            },
            f"{provider}:{model_name}",
        )

    user_prompt = f"QUESTION:\n{question}\n\nRETRIEVED SOURCES:\n{context_block}\n\nRespond strictly in JSON."

    if provider == "gemini":
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
            payload = {
                "system_instruction": {"parts": [{"text": _system_prompt()}]},
                "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                "generationConfig": {
                    "temperature": 0.1,
                    "responseMimeType": "application/json",
                },
            }
            with httpx.Client(timeout=45.0) as client:
                resp = client.post(url, params={"key": settings.GEMINI_API_KEY}, json=payload)
                resp.raise_for_status()
                text_out = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
            parsed = _extract_json_obj(text_out)
            if parsed:
                return parsed, f"gemini:{model_name}"
        except Exception as exc:
            logger.warning("Gemini generation failed, falling back to local extractive: %s", exc)

    if provider == "ollama":
        try:
            payload = {
                "model": model_name,
                "messages": [
                    {"role": "system", "content": _system_prompt()},
                    {"role": "user", "content": user_prompt},
                ],
                "stream": False,
                "format": "json",
                "options": {"temperature": 0.1},
            }
            with httpx.Client(timeout=60.0) as client:
                resp = client.post(f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/chat", json=payload)
                resp.raise_for_status()
                text_out = resp.json()["message"]["content"]
            parsed = _extract_json_obj(text_out)
            if parsed:
                return parsed, f"ollama:{model_name}"
        except Exception as exc:
            logger.warning("Ollama generation failed, falling back to local extractive: %s", exc)

    return _extractive_synthesize(question, chunks, query_tags), "local:extractive-evidence-synthesizer"
