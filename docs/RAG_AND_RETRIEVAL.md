# RAG and Retrieval Architecture

## Multi-Channel Hybrid Retrieval
1. **BM25 Keyword Channel (SQLite FTS5)**: Weighted across filename (`1.5`), section heading (`2.0`), engineering tags (`3.5`), and body content (`1.0`).
2. **Exact Engineering Tag Channel**: Deterministic tag extraction matches equipment tags (`P-101A`), instrument tags (`PT-101`, `PSV-401`), pipe numbers (`4"-P-101-CS150`), drawing numbers (`PID-001-REV3`), and standards (`ASME B31.3`).
3. **Dense Semantic Channel**: L2-normalized vector cosine similarity using the configured provider (`local` zero-key signed hashing + subword n-grams, `sentence-transformers`, `gemini-embedding-001`, or `ollama`).
4. **Reciprocal Rank Fusion (RRF)**: Combines all channels robustly (`k=60`).
5. **Multi-Signal Reranker**: Boosts exact phrase matches, query-term coverage, heading relevance, tag overlap, structured table relevance (when numeric/table intent is detected), and multi-channel agreement.

## Anti-Hallucination & Grounding
- Minimum evidence threshold rejects unrelated questions with `Not found / insufficient evidence`.
- **Source Validator** verifies every citation against the exact retrieved chunk set (document ID, page number, snippet token overlap).
- **Conflict Detector** scans cross-document retrieved passages sharing the same equipment tag & engineering unit for differing numeric specifications (e.g., `16 bar` vs `20 bar`) and explicitly flags `Conflicting information`.
- Low OCR confidence (`< 0.78`) and P&ID/PFD citations automatically attach human-verification limitation notices.
