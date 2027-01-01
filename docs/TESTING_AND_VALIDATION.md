# Testing and Validation Report

## Automated E2E Test Suite (`tests/test_platform_e2e.py`)

Executed against a live `uvicorn` HTTP server with an isolated SQLite + FTS5 database, private UUID vault, and Tesseract OCR v5.5:

```text
python -m pytest tests/test_platform_e2e.py -v
12 passed, 9 warnings in 26.73s
```

| Test | What Was Verified | Result |
| :--- | :--- | :--- |
| `test_health_and_auth_enforcement` | `/api/health` returns `ok`; unauthenticated `/api/documents` returns `401` | **PASS** |
| `test_validation_rejects_unsupported_empty_and_corrupted` | Rejects `.exe`, 0-byte PDF, and spoofed PDF magic bytes with `400` | **PASS** |
| `test_batch_ingest_all_formats_and_dedupe` | Batch uploads & indexes PDF, DOCX, XLSX, PPTX, and P&ID PNG (OCR); detects duplicate SHA-256 upload | **PASS** |
| `test_excel_formula_preservation` | Verifies `=ROUND(...)` Excel formula is preserved in `document_tables.formulas_json` | **PASS** |
| `test_hybrid_retrieval_exact_tags_and_citations` | Exact tag query (`P-101A`) returns verified page-level citations across documents; unrelated query returns `Not found / insufficient evidence` | **PASS** |
| `test_dashboard_and_settings_endpoints` | Live KPI counts match indexed documents; `/api/settings/info` never leaks `SECRET_KEY` or `GEMINI_API_KEY` | **PASS** |
| `test_document_reprocess_and_delete` | Incremental reprocess increments `processing_version`; delete removes doc & returns `404` | **PASS** |
| `test_scanned_pdf_ocr_extraction` | Image-only PDF (zero text layer) triggers selective Tesseract OCR (`ocr_used=True`, `ocr_pages_count=1`) and extracts engineering content | **PASS** |
| `test_corrupted_office_fails_gracefully` | Corrupted `.docx` (valid ZIP header, corrupt XML body) is marked `failed` with error message while server stays healthy | **PASS** |
| `test_summary_intent_explain_pdf_in_brief` | `"Explain the PDF in brief"` retrieves Scope/key sections (skipping RTI/cover boilerplate) and returns grounded overview with citations | **PASS** |
| `test_off_topic_and_emotional_guardrail_blocks_pre_llm` | Blocks `"I love you"`, marriage proposals, jokes, casual chat, weather, and love letters pre-LLM (`0` AI credits spent) | **PASS** |
| `test_extracted_figures_serve_browser_safe_png` | All extracted PDF images convert to valid RGB `image/png` streams verifiable by browsers | **PASS** |

## RAG Benchmark Results (`tests/benchmark_rag.py`)

Run against a synthetic 6-document multi-format engineering corpus (digital PDF, scanned image-only PDF, conflicting DOCX, Excel workbook with formulas, PowerPoint deck, P&ID PNG drawing) and 9 verified Q&A items (7 supported + 2 unsupported):

```text
=== EngDoc IQ RAG Benchmark Results ===
Processing Success Rate : 6/6 (100.0%)
Avg Ingestion Time      : 328.4 ms/doc
Retrieval Recall@3      : 7/7 (100.0%)
Verified Citation Acc.  : 7/7 (100.0%)
Unsupported Rejection   : 2/2 (100.0%)
Mean Query Latency      : 4.3 ms
```

> **Note:** Benchmark scores above are on the small synthetic engineering test suite and confirm pipeline correctness—not a claim of 100% accuracy on arbitrary real-world 10,000-page archives. Re-run `tests/benchmark_rag.py` after adding domain-specific customer documents and questions.

## Frontend Production Build

```text
cd frontend && npm run build
vite v6.4.6 building for production...
✓ 1587 modules transformed.
dist/index.html                   0.79 kB │ gzip:  0.45 kB
dist/assets/index-CjAxWtgD.css   21.88 kB │ gzip:  4.83 kB
dist/assets/index-B_I-9YCW.js   222.09 kB │ gzip: 63.60 kB
✓ built in 4.21s
```
