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
        "me", "give", "show", "find", "list", "all", "short", "brief", "words", "page", "pages",
        "section", "sections", "pdf", "doc", "document", "file", "explain", "summary", "summarize",
    }
)


_groq_rr_index = 0
_GROQ_FALLBACK_MODELS = ("llama-3.3-70b-versatile", "llama-3.1-8b-instant")


def _wrap_plain_answer(text_out: str, chunks: list[RetrievedChunk]) -> dict[str, Any]:
    """Wrap a non-JSON plain-text LLM answer cleanly so valid answers are never discarded."""
    cleaned = text_out.strip()
    distinct_docs = {c.document_id for c in chunks}
    return {
        "answer": cleaned,
        "supporting_evidence": [
            {"source_id": i, "excerpt": c.content[:260].strip()}
            for i, c in enumerate(chunks[:4], start=1)
        ],
        "evidence_status": "Supported by multiple sources" if len(distinct_docs) > 1 else "Explicitly documented",
        "limitations": [],
    }


def _call_groq_with_rotation(
    keys: list[str],
    model_name: str,
    system_prompt: str,
    user_prompt: str,
    chunks: list[RetrievedChunk] | None = None,
) -> tuple[dict[str, Any] | None, str | None, str]:
    """Call Groq chat completions with round-robin rotation, failover across keys,
    and automatic retry without strict JSON mode if Groq returns json_validate_failed.

    Returns (parsed_json_or_none, last_error_or_none, model_used).
    """
    global _groq_rr_index
    if not keys:
        return None, "No Groq API keys configured.", model_name

    url = "https://api.groq.com/openai/v1/chat/completions"
    start = _groq_rr_index % len(keys)
    _groq_rr_index = (start + 1) % len(keys)
    ordered = keys[start:] + keys[:start]

    models_to_try = [model_name] + [m for m in _GROQ_FALLBACK_MODELS if m != model_name]
    last_error: str | None = None

    with httpx.Client(timeout=45.0) as client:
        for active_model in models_to_try:
            for attempt, api_key in enumerate(ordered, start=1):
                for use_json_mode in (True, False):
                    try:
                        payload: dict[str, Any] = {
                            "model": active_model,
                            "messages": [
                                {"role": "system", "content": system_prompt},
                                {"role": "user", "content": user_prompt},
                            ],
                            "temperature": 0.25,
                        }
                        if use_json_mode:
                            payload["response_format"] = {"type": "json_object"}

                        resp = client.post(
                            url,
                            headers={"Authorization": f"Bearer {api_key}"},
                            json=payload,
                        )
                        if resp.status_code == 200:
                            text_out = resp.json()["choices"][0]["message"]["content"]
                            parsed = _extract_json_obj(text_out)
                            if parsed:
                                return parsed, None, active_model
                            if not use_json_mode and text_out.strip():
                                return _wrap_plain_answer(text_out, chunks or []), None, active_model
                            last_error = f"Groq returned non-JSON response on {active_model}"
                            continue

                        err_body = ""
                        try:
                            err_body = resp.json().get("error", {}).get("message", "")[:180]
                        except Exception:
                            err_body = (resp.text or "")[:180]

                        last_error = f"HTTP {resp.status_code} ({active_model}): {err_body}".strip()
                        logger.warning(
                            "Groq key slot %d/%d failed: %s", attempt, len(ordered), last_error
                        )

                        # If strict JSON validation failed on Groq side, retry this same key without response_format
                        if resp.status_code == 400 and use_json_mode and "json" in err_body.lower():
                            continue

                        # If model is unavailable/decommissioned, break to try fallback model
                        if resp.status_code in (400, 404) and any(
                            k in err_body.lower() for k in ("model", "decommission", "not found", "does not exist")
                        ):
                            break

                        # Auth/rate-limit/server error: rotate to next key
                        break
                    except Exception as exc:
                        last_error = f"Connection error ({active_model}): {exc}"
                        logger.warning("Groq key slot %d/%d exception: %s", attempt, len(ordered), exc)
                        break
                else:
                    continue
                # If model error occurred, jump out of key loop to try next fallback model
                if last_error and any(
                    k in last_error.lower() for k in ("decommission", "not found", "does not exist")
                ):
                    break

    return None, last_error, model_name


def test_llm_connection() -> dict[str, Any]:
    """Run a tiny live diagnostic call against the active LLM provider and report exact status."""
    import time

    settings = get_settings()
    provider, model_name = active_llm_info()
    t0 = time.perf_counter()

    if provider == "local":
        return {
            "ok": True,
            "provider": "local",
            "model": model_name,
            "latency_ms": 0,
            "message": "Running in Built-in Exact Quote Mode (no API keys configured).",
        }

    if provider == "groq":
        keys = settings.groq_api_keys
        results: list[dict[str, Any]] = []
        with httpx.Client(timeout=20.0) as client:
            for idx, key in enumerate(keys, start=1):
                kt0 = time.perf_counter()
                try:
                    resp = client.post(
                        "https://api.groq.com/openai/v1/chat/completions",
                        headers={"Authorization": f"Bearer {key}"},
                        json={
                            "model": model_name,
                            "messages": [{"role": "user", "content": "Reply with OK"}],
                            "max_tokens": 5,
                        },
                    )
                    ms = int((time.perf_counter() - kt0) * 1000)
                    if resp.status_code == 200:
                        results.append({"slot": idx, "ok": True, "status": 200, "latency_ms": ms, "detail": "OK"})
                    else:
                        msg = ""
                        try:
                            msg = resp.json().get("error", {}).get("message", "")[:160]
                        except Exception:
                            msg = (resp.text or "")[:160]
                        results.append({"slot": idx, "ok": False, "status": resp.status_code, "latency_ms": ms, "detail": msg})
                except Exception as exc:
                    ms = int((time.perf_counter() - kt0) * 1000)
                    results.append({"slot": idx, "ok": False, "status": 0, "latency_ms": ms, "detail": str(exc)[:160]})

        any_ok = any(r["ok"] for r in results)
        return {
            "ok": any_ok,
            "provider": "groq",
            "model": model_name,
            "latency_ms": int((time.perf_counter() - t0) * 1000),
            "keys_tested": results,
            "message": (
                f"{sum(1 for r in results if r['ok'])}/{len(results)} Groq key(s) working on {model_name}."
                if any_ok
                else f"All {len(results)} Groq key(s) failed — check key details below."
            ),
        }

    return {
        "ok": True,
        "provider": provider,
        "model": model_name,
        "latency_ms": int((time.perf_counter() - t0) * 1000),
        "message": f"Configured provider: {provider} ({model_name}).",
    }


def active_llm_info() -> tuple[str, str]:
    settings = get_settings()
    prov = settings.LLM_PROVIDER.lower()
    if prov == "auto":
        if settings.groq_api_keys:
            return "groq", settings.GROQ_MODEL
        if settings.GEMINI_API_KEY:
            return "gemini", settings.GEMINI_MODEL
        if settings.OPENAI_API_KEY:
            return "openai", settings.OPENAI_MODEL
        return "local", "extractive-evidence-synthesizer"
    if prov == "groq" and settings.groq_api_keys:
        return "groq", settings.GROQ_MODEL
    if prov == "gemini" and settings.GEMINI_API_KEY:
        return "gemini", settings.GEMINI_MODEL
    if prov == "openai" and settings.OPENAI_API_KEY:
        return "openai", settings.OPENAI_MODEL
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


_BOILERPLATE_LINES = (
    "right to information",
    "disclosure to promote",
    "parliament of india",
    "public authorities",
    "transparency and accountability",
    "blank page protected by copyright",
    "protected by copyright",
    "attached publication",
    "and whereas",
)


def _clean_chunk_text(raw: str) -> str:
    """Collapse PDF hard line-breaks into clean readable prose while keeping sentences intact."""
    # Join hyphenated line wraps like 'refrac-\ntory' -> 'refractory'
    text = re.sub(r"-\s*\n\s*", "", raw)
    # Collapse all newlines/tabs/multiple spaces into single spaces
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _extractive_summarize(chunks: list[RetrievedChunk]) -> dict[str, Any]:
    """Build a crisp, readable grounded summary from complete sentences of representative pages."""
    selected: list[tuple[str, int, RetrievedChunk]] = []
    seen_norm: set[str] = set()

    for idx, c in enumerate(chunks, start=1):
        prose = _clean_chunk_text(c.content)
        if not prose or any(b in prose.lower() for b in _BOILERPLATE_LINES):
            continue
        # Split on REAL sentence boundaries only (not PDF line breaks!)
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", prose) if len(s.strip()) >= 35]
        if not sentences and len(prose) >= 35:
            sentences = [prose[:320]]

        picked_for_chunk = False
        for sent in sentences:
            low = sent.lower()
            if any(b in low for b in _BOILERPLATE_LINES):
                continue
            if sent.startswith("| ---") or sent.startswith("|---"):
                continue
            # Skip broken mid-word fragments (e.g. 'ssified into three grades') or ALL-CAPS headers alone
            if sent[0].islower():
                continue
            letters = [ch for ch in sent if ch.isalpha()]
            if letters and sum(1 for ch in letters if ch.isupper()) / len(letters) > 0.85 and len(sent) < 70:
                continue

            key = re.sub(r"\W+", "", low)[:70]
            if key in seen_norm:
                continue
            seen_norm.add(key)
            selected.append((sent[:320], idx, c))
            picked_for_chunk = True
            break

        if not picked_for_chunk and len(prose) >= 40 and not prose[0].islower():
            # Fallback to the clean opening prose slice of this chunk
            snippet = prose[:260].rsplit(" ", 1)[0]
            key = re.sub(r"\W+", "", snippet.lower())[:70]
            if key not in seen_norm and not any(b in snippet.lower() for b in _BOILERPLATE_LINES):
                seen_norm.add(key)
                selected.append((snippet, idx, c))

        if len(selected) >= 6:
            break

    if not selected:
        top = chunks[0]
        clean_top = _clean_chunk_text(top.content)[:300]
        selected.append((clean_top, 1, top))

    distinct_docs = {ch.document_id for _, _, ch in selected}
    doc_names = sorted({ch.filename for _, _, ch in selected})
    heading_line = f"Here is a brief overview based on {', '.join(doc_names[:3])}:\n\n"

    bullets = []
    for sent, src_idx, ch in selected:
        loc_label = f"Page {ch.page_number}"
        if ch.sheet_name:
            loc_label = f"Sheet {ch.sheet_name}"
        elif ch.slide_number is not None:
            loc_label = f"Slide {ch.slide_number}"
        bullets.append(f"• {loc_label}: {sent} [Source {src_idx}]")

    return {
        "answer": heading_line + "\n".join(bullets),
        "supporting_evidence": [{"source_id": src_idx, "excerpt": sent} for sent, src_idx, _ in selected],
        "evidence_status": "Supported by multiple sources" if len(distinct_docs) > 1 else "Explicitly documented",
        "limitations": [
            "Summary is generated verbatim from key sections of your file(s). Add GEMINI_API_KEY or OPENAI_API_KEY in server settings for natural essay-style answers."
        ],
    }


def _term_stem_set(terms: set[str]) -> set[str]:
    """Lightweight prefix stemmer so 'grades' matches 'grade', 'pressures' matches 'pressure', etc."""
    stems: set[str] = set()
    for t in terms:
        stems.add(t)
        if len(t) >= 5:
            stems.add(t.rstrip("s"))
            stems.add(t[:5])
    return stems


def _extractive_synthesize(
    question: str,
    chunks: list[RetrievedChunk],
    query_tags: list[str],
    is_summary: bool = False,
) -> dict[str, Any]:
    """Zero-key, zero-hallucination extractive evidence synthesizer.

    Handles both targeted technical questions (with lightweight stem matching)
    AND summary/overview requests.
    """
    if is_summary:
        return _extractive_summarize(chunks)

    q_terms = {t for t in _WORD_RE.findall(question.lower()) if t not in _STOP and len(t) >= 2}
    q_stems = _term_stem_set(q_terms)
    q_tags_up = {t.upper() for t in query_tags}

    scored_sents: list[tuple[float, str, int, RetrievedChunk]] = []
    for idx, c in enumerate(chunks, start=1):
        lines = [ln.strip() for ln in _SENT_SPLIT_RE.split(c.content) if len(ln.strip()) >= 28]
        for ln in lines:
            if ln.startswith("| ---") or ln.startswith("|---"):
                continue
            ln_low = ln.lower()
            ln_terms = set(_WORD_RE.findall(ln_low))
            ln_stems = _term_stem_set(ln_terms)
            exact_ov = len(q_terms & ln_terms) / max(len(q_terms), 1) if q_terms else 0.0
            stem_ov = len(q_stems & ln_stems) / max(len(q_stems), 1) if q_stems else 0.0
            overlap = max(exact_ov, stem_ov * 0.85)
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
        "You are TraceVault, an intelligent ChatGPT/Gemini-quality document assistant.\n"
        "RULES:\n"
        "1. Answer ONLY questions directly related to the provided document sources. "
        "If the question is personal, emotional, casual chat, or unrelated to the uploaded files, "
        "refuse politely with: 'Please ask questions only related to your uploaded files.'\n"
        "2. Adapt your answer style and format strictly to what the user asked "
        "(e.g., if they ask for an essay in 150 words, write a cohesive ~150-word essay; "
        "if they ask for bullet points, give clean bullets; if they ask for a table, give a table; "
        "if they ask a direct question, answer directly and concisely).\n"
        "3. Use ONLY facts explicitly present in the provided sources. Never fabricate specs, tags, or page numbers.\n"
        "4. Cite factual claims inline using [Source N] matching the exact source numbers provided.\n"
        "5. Preserve exact technical values and engineering units without silently converting them.\n"
        "6. If sources contradict each other, clearly flag the conflict and cite both.\n"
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
    is_summary: bool = False,
    history: list[dict[str, str]] | None = None,
) -> tuple[dict[str, Any], str]:
    """Generate an adaptive, citation-grounded answer using Gemini, OpenAI/ChatGPT/Groq, Ollama, or Local mode."""
    settings = get_settings()
    provider, model_name = active_llm_info()
    context_block = _build_context_block(chunks)[:14000]
    fallback_reason: str | None = None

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

    history_block = ""
    if history:
        turns = [f"{m['role'].upper()}: {m['content'][:400]}" for m in history[-6:]]
        history_block = "RECENT CONVERSATION:\n" + "\n".join(turns) + "\n\n"

    user_prompt = (
        f"{history_block}QUESTION (follow the user's requested format, length, and tone exactly):\n{question}\n\n"
        f"RETRIEVED SOURCES:\n{context_block}\n\nRespond strictly in JSON."
    )

    if provider == "groq":
        parsed, fallback_reason, used_model = _call_groq_with_rotation(
            settings.groq_api_keys, model_name, _system_prompt(), user_prompt, chunks=chunks
        )
        if parsed:
            return parsed, f"groq:{used_model}"

    if provider == "gemini":
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
            payload = {
                "system_instruction": {"parts": [{"text": _system_prompt()}]},
                "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                "generationConfig": {
                    "temperature": 0.25,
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

    if provider == "openai":
        try:
            url = f"{settings.OPENAI_BASE_URL.rstrip('/')}/chat/completions"
            payload = {
                "model": model_name,
                "messages": [
                    {"role": "system", "content": _system_prompt()},
                    {"role": "user", "content": user_prompt},
                ],
                "temperature": 0.25,
                "response_format": {"type": "json_object"},
            }
            with httpx.Client(timeout=45.0) as client:
                resp = client.post(
                    url,
                    headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
                    json=payload,
                )
                resp.raise_for_status()
                text_out = resp.json()["choices"][0]["message"]["content"]
            parsed = _extract_json_obj(text_out)
            if parsed:
                return parsed, f"openai:{model_name}"
        except Exception as exc:
            logger.warning("OpenAI/compatible generation failed, falling back to local extractive: %s", exc)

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

    result = _extractive_synthesize(question, chunks, query_tags, is_summary=is_summary)
    if fallback_reason:
        lims = list(result.get("limitations") or [])
        lims.insert(0, f"Live AI unavailable ({fallback_reason}). Showing verified exact quotes instead.")
        result["limitations"] = lims
        return result, "local:fallback-after-llm-error"
    return result, "local:extractive-evidence-synthesizer"
