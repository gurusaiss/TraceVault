# API Documentation

Interactive OpenAPI documentation is served live at `GET /api/docs` when the backend is running.

## Authentication (`/api/auth`)
- `POST /api/auth/register` — Register a new user (`engineer` or `viewer`). Returns JWT.
- `POST /api/auth/login` — Authenticate and receive JWT `access_token`.
- `GET /api/auth/me` — Return current authenticated user profile.

## Documents (`/api/documents`)
- `POST /api/documents/upload` — Single file upload with extension, MIME, magic-byte, size, and SHA-256 checks.
- `POST /api/documents/batch-upload` — Multi-file batch upload returning `accepted`, `duplicates`, `rejected`.
- `GET /api/documents` — List documents with filters (`q`, `document_type`, `status`, `project_code`).
- `GET /api/documents/{id}` — Document metadata and processing stats.
- `GET /api/documents/{id}/file` — Authenticated inline stream of original file (supports `?token=` for iframe PDF viewer).
- `GET /api/documents/{id}/figures/{fig_id}/image` — Authenticated stream of extracted figure/drawing image.
- `POST /api/documents/{id}/reprocess` — Increment version and re-index a single document.
- `DELETE /api/documents/{id}` — Delete document, FTS5 entries, extracted artifacts, and vault files.

## Search & AI Assistant (`/api/search`, `/api/chat`)
- `POST /api/search` — Hybrid/keyword/semantic search with metadata filtering (`document_ids`, `document_type`, `project_code`, `drawing_number`, `section`, `page_number`).
- `POST /api/chat/ask` — Grounded question answering returning `StructuredAnswer` (`answer`, `supporting_evidence`, `citations`, `evidence_status`, `limitations`, `conflicts_detected`, `latency_ms`).
- `GET /api/chat/conversations` — List user's saved conversations.
- `GET /api/chat/conversations/{id}/messages` — Retrieve messages and verified citations.
- `DELETE /api/chat/conversations/{id}` — Delete a conversation.

## Source Explorer, Monitor, Dashboard & Settings
- `GET /api/explorer/documents/{id}` — Pages, structured tables (+ formulas), figures, and chunks.
- `GET /api/jobs` / `GET /api/jobs/{id}` — Background ingestion job status, stage progress, OCR counts, and logs.
- `GET /api/dashboard/stats` — Live KPIs, KB status, document-type breakdown, and recent audit activity.
- `GET /api/settings/info` — Runtime configuration & health (never returns secret keys).
- `GET /api/health` — Public liveness check.
