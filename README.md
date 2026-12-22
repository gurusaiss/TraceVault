# TraceVault — AI-Powered Engineering Document Intelligence & Retrieval Platform

> **Repository:** https://github.com/gurusaiss/TraceVault  
> **Live Demo (Render):** https://tracevault.onrender.com  
> **Core Principle:** *"Every technical answer must be traceable to evidence in the original engineering documentation. When evidence is unavailable, the system must say so rather than invent an answer."*

TraceVault is a production-oriented, full-stack Engineering Document Intelligence & Hybrid RAG platform designed for heterogeneous engineering collections (PDF reports, scanned specs, Word documents, Excel calculation workbooks with formulas, PowerPoint decks, and P&ID/PFD drawings).

## Key Capabilities

- **Multi-Format Document Intelligence**:
  - **PDF**: `PyMuPDF` (fast page text, font-size heading detection, embedded figures) + `pdfplumber` (structured tables) + selective **Tesseract OCR v5.5** on scanned/low-text pages only.
  - **DOCX**: `python-docx` preserving heading hierarchy, paragraphs, tables, and embedded images.
  - **XLSX / XLSM**: Dual-pass `openpyxl` preserving worksheet names, cell coordinates, **formulas**, **calculated values**, headers, and detected units.
  - **PPTX**: `python-pptx` preserving slide numbers, titles, text blocks, speaker notes, tables, and images.
  - **P&IDs / PFDs / Engineering Drawings**: Dedicated OCR + deterministic tag extractor (equipment tags, instrument tags, pipe/line numbers, drawing numbers, standards) with explicit schematic uncertainty notices.
- **Hybrid Engineering Retrieval Engine**:
  - **BM25 Keyword Search** (SQLite FTS5 with tag-preserving tokenizer).
  - **Exact Engineering Tag Matching** (`P-101A`, `PSV-401`, `4"-P-101-CS150`, `ASME B31.3`, `PID-001-REV3`).
  - **Dense Semantic Vector Search** (Zero-key local feature-hashing/subword embeddings by default; pluggable `sentence-transformers`, `gemini-embedding-001`, or `ollama`).
  - **Reciprocal Rank Fusion (RRF, k=60)** + **Multi-Signal Reranking** + **Metadata Filtering**.
- **Anti-Hallucination & Traceable Citations**:
  - Structured answers with **Evidence Status** (`Explicitly documented`, `Supported by multiple sources`, `Inferred`, `Conflicting information`, `Not found / insufficient evidence`).
  - Post-generation **Source Validator** & **Cross-Document Numeric Conflict Detector**.
  - **Split-Screen Document Viewer**: Clicking any citation opens the original PDF/drawing/table/page right beside the answer with highlighted evidence snippets.
- **Enterprise SaaS Frontend**: Dashboard, Document Library (drag-and-drop batch upload), AI Assistant, Source Explorer, Processing Monitor, and Settings.
- **Security & Local-First Privacy**: JWT + PBKDF2-HMAC-SHA256 auth, RBAC (`admin`, `engineer`, `viewer`), private UUID vault (no public document URLs), magic-byte upload validation, SHA-256 deduplication, and audit logs.

## Quick Start (Zero External API Keys Needed)

### 1. Backend
```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
API Docs: `http://127.0.0.1:8000/api/docs`

### 2. Frontend
```bash
cd frontend
npm install
npm run dev
```
Open: `http://localhost:5173`

**Default Local Admin Account:**
- Email: `admin@engdociq.local`
- Password: `EngDocAdmin!2026`

## Run Tests
```bash
python -m pytest tests/test_platform_e2e.py -v
```

## Documentation Index
- [Research & Technical Decisions](docs/RESEARCH_AND_TECHNICAL_DECISIONS.md)
- [System Architecture](docs/SYSTEM_ARCHITECTURE.md)
- [Database Schema](docs/DATABASE_SCHEMA.md)
- [API Documentation](docs/API_DOCUMENTATION.md)
- [Ingestion Pipeline](docs/INGESTION_PIPELINE.md)
- [RAG & Retrieval](docs/RAG_AND_RETRIEVAL.md)
- [Security & Privacy](docs/SECURITY_AND_PRIVACY.md)
- [Testing & Validation](docs/TESTING_AND_VALIDATION.md)
- [Deployment Guide](docs/DEPLOYMENT_GUIDE.md)
- [Known Limitations](docs/KNOWN_LIMITATIONS.md)
- [Implementation Progress](docs/IMPLEMENTATION_PROGRESS.md)
