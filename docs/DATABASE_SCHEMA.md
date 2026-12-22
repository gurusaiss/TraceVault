# Database Schema

EngDoc IQ uses SQLAlchemy 2.0 with **SQLite (WAL mode + FTS5)** by default for zero-friction local execution, and supports **PostgreSQL (+ pgvector)** via `DATABASE_URL`.

## Tables

| Table | Purpose | Key Columns |
| :--- | :--- | :--- |
| `users` | Auth & RBAC | `id`, `email` (unique), `full_name`, `password_hash`, `role` (`admin`\|`engineer`\|`viewer`), `is_active`, `created_at` |
| `documents` | Master document registry | `id`, `filename`, `storage_key`, `file_ext`, `mime_type`, `file_size_bytes`, `sha256_hash` (unique index), `document_type`, `project_code`, `drawing_number`, `revision`, `page_count`, `status` (`queued`\|`processing`\|`indexed`\|`failed`), `processing_version`, `ocr_used`, `error_message`, `metadata_json`, `uploaded_by`, `created_at`, `updated_at` |
| `document_pages` | Page / slide / sheet records | `id`, `document_id`, `page_number`, `label` (e.g. `Page 4`, `Slide 2`, `Sheet: Calc`), `section_heading`, `text_content`, `extraction_method`, `ocr_confidence`, `is_scanned`, `width`, `height` |
| `document_chunks` | Retrieval units with full provenance | `id`, `document_id`, `page_id`, `chunk_index`, `content`, `content_type` (`text`\|`table`\|`sheet`\|`slide`\|`drawing`), `page_number`, `section_heading`, `subsection`, `slide_number`, `sheet_name`, `cell_range`, `table_id`, `figure_id`, `extraction_method`, `processing_version`, `ocr_confidence`, `engineering_tags_json`, `token_estimate`, `embedding_blob` |
| `document_tables` | Preserved structured tables | `id`, `document_id`, `page_number`, `table_ref`, `title`, `sheet_name`, `cell_range`, `headers_json`, `rows_json`, `formulas_json`, `markdown` |
| `document_figures` | Extracted images / drawings / P&IDs | `id`, `document_id`, `page_number`, `figure_ref`, `storage_key`, `mime_type`, `width`, `height`, `caption`, `ocr_text`, `detected_tags_json` |
| `chunks_fts` | SQLite FTS5 virtual table (BM25) | `chunk_id`, `document_id`, `filename`, `section_heading`, `engineering_tags`, `content` |
| `processing_jobs` | Background ingestion tracker | `id`, `document_id`, `status`, `stage`, `progress_pct`, `pages_processed`, `total_pages`, `ocr_pages`, `error_message`, `started_at`, `finished_at`, `duration_ms`, `log_json` |
| `conversations` | Chat sessions | `id`, `user_id`, `title`, `filter_json`, `created_at`, `updated_at` |
| `messages` | Messages + verified citations | `id`, `conversation_id`, `role`, `content`, `evidence_status`, `answer_json`, `citations_json`, `retrieval_meta_json`, `created_at` |
| `audit_logs` | Security & compliance trail | `id`, `user_id`, `action`, `resource_type`, `resource_id`, `detail_json`, `ip_address`, `created_at` |

## Versioning & Incremental Updates

- Every `document` tracks `sha256_hash` (preventing accidental duplicate ingestion) and `processing_version`.
- Reprocessing deletes **only** that document's pages, chunks, tables, figures, and FTS5 entries before re-indexing—never affecting the rest of the knowledge base.
- Deletion removes database rows, FTS5 entries, extracted figures, and the vault file inside a single controlled flow.
