# System Architecture

## High-Level Flow

```mermaid
flowchart TD
    A["User / Frontend (React + Vite + Tailwind)"] -->|JWT Auth + REST API| B["FastAPI Backend"]
    B --> C["Security & File Validator<br/>(Ext, MIME, Magic Bytes, Size, SHA-256)"]
    C --> D["Private UUID Document Vault"]
    C --> E["Async Ingestion Worker Pool"]
    E --> F{"Document Classifier"}
    F -->|PDF| G["PyMuPDF + pdfplumber<br/>(Text, Headings, Tables, Images)"]
    F -->|Scanned Page / Drawing| H["Tesseract OCR v5.5<br/>+ Engineering Tag Extractor"]
    F -->|DOCX| I["python-docx<br/>(Hierarchy, Tables, Media)"]
    F -->|XLSX / XLSM| J["openpyxl Dual-Pass<br/>(Formulas + Calculated Values + Coords)"]
    F -->|PPTX| K["python-pptx<br/>(Slides, Titles, Notes, Tables, Media)"]
    G --> L["Structure-Aware Chunker"]
    H --> L
    I --> L
    J --> L
    K --> L
    L --> M["SQLite FTS5 (BM25)<br/>+ Engineering Tag Index"]
    L --> N["Dense Vector Index<br/>(Local TF-IDF/LSA | Sentence-Transformers | Gemini)"]
    A -->|Natural-Language Question| O["Query Understanding<br/>(Tags, Codes, Drawing IDs, Intent)"]
    O --> P["Hybrid Retrieval Engine<br/>(BM25 + Dense + Tag Boost + Metadata Filters + RRF)"]
    M --> P
    N --> P
    P --> Q["Multi-Signal Reranker<br/>+ Contextual Sibling Expansion"]
    Q --> R["Grounded Answer Generator<br/>(Gemini | Ollama | Local Extractive)"]
    R --> S["Source Validator & Conflict Detector"]
    S --> T["Structured Answer + Verified Page-Level Citations"]
    T --> A
```

## Module Layout

- `backend/app/core/`: Settings, JWT/PBKDF2 security, RBAC, logging, database engine.
- `backend/app/models/`: SQLAlchemy ORM models (`User`, `Document`, `DocumentPage`, `DocumentChunk`, `DocumentTable`, `DocumentFigure`, `ProcessingJob`, `Conversation`, `Message`, `AuditLog`).
- `backend/app/schemas/`: Pydantic v2 request/response contracts.
- `backend/app/services/storage.py`: Private UUID file vault, SHA-256 dedupe, magic-byte validation, secure deletion.
- `backend/app/services/ingestion/`: Format-specific parsers (`pdf_parser.py`, `office_parser.py`, `drawing_parser.py`, `tag_extractor.py`, `chunker.py`, `pipeline.py`).
- `backend/app/services/rag/`: `embeddings.py`, `retriever.py`, `reranker.py`, `generator.py`, `validator.py`, `engine.py`.
- `backend/app/services/jobs.py`: Persistent background job runner with stage progress & error isolation.
- `backend/app/api/routes/`: `auth.py`, `documents.py`, `search.py`, `chat.py`, `explorer.py`, `jobs.py`, `dashboard.py`, `settings.py`, `health.py`.
- `frontend/`: React + TypeScript + Vite + Tailwind CSS enterprise app with split-screen document viewer.
- `tests/`: Automated pytest suite + synthetic engineering document generator + RAG benchmark.
