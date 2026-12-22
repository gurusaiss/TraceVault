# Research and Technical Decisions

> **Platform:** EngDoc IQ — AI-Powered Engineering Document Intelligence & Retrieval Platform  
> **Date:** 2026-12-22  
> **Target Workload:** ~100 heterogeneous engineering documents, ~100 pages/document (~10,000 pages total)

---

## 1. Technologies Investigated

We evaluated current open-source frameworks, libraries, OCR engines, embedding models, LLM providers, vector databases, and backend stacks against the platform's core requirements: **accuracy, traceability, multi-format structural preservation, free/local-first viability, and enterprise security**.

### A. Document Ingestion & Parsing

| Tool | Formats | Structure / Tables | OCR | Speed | License | Verdict |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **PyMuPDF (`fitz`)** | PDF, XPS, images | Fast text blocks, font sizes (headings), images, bounding boxes | Optional add-on | Extremely fast (C core) | AGPL v3 (commercial license for closed-source SaaS) | **Selected (Primary PDF engine)** for page-level text, font/heading heuristics, image extraction, and rasterizing scanned pages. |
| **pdfplumber** | Born-digital PDF | Coordinate-based geometric table reconstruction | None | Moderate (Python) | MIT | **Selected (PDF table extractor)** for structured digital engineering tables with explicit grid lines. |
| **Docling (IBM)** | PDF, DOCX, PPTX, HTML, images | Deep-learning layout & TableFormer | Built-in | Slow on CPU; heavy PyTorch deps | MIT | **Evaluated / Optional upgrade** for complex borderless tables on GPU-equipped deployments. Too heavy as a mandatory dependency in constrained local environments. |
| **Unstructured** | Multi-format | Partitioned elements | Optional | Moderate | Apache 2.0 | **Not selected** — heavier dependency tree and less deterministic cell-coordinate retention than dedicated Office parsers. |
| **Apache Tika** | Multi-format | Flattened text/metadata | Via Tesseract | Fast (JVM) | Apache 2.0 | **Not selected** — requires JVM sidecar and loses Excel formulas and fine-grained layout structure. |
| **python-docx** | `.docx` | Headings, paragraphs, tables, styles, embedded media | N/A | Fast | MIT | **Selected (DOCX)** for exact section hierarchy and table extraction. |
| **openpyxl** | `.xlsx` / `.xlsm` | Sheets, cell coords, **formulas (`data_only=False`) + cached values (`data_only=True`)** | N/A | Fast | MIT | **Selected (Excel)** for formula + value + coordinate preservation. |
| **python-pptx** | `.pptx` | Slides, titles, shapes, notes, tables, images | N/A | Fast | MIT | **Selected (PowerPoint)** for slide-level extraction. |
| **Tesseract OCR v5.5** | Raster images, scanned PDFs | Line/word OCR with confidence scores | Native | Moderate | Apache 2.0 | **Selected (OCR)** — already installed locally (`tesseract v5.5.0`) and zero-cost offline. |
| **PaddleOCR / OCRmyPDF** | Images / PDFs | Strong CJK/layout OCR (PaddleOCR); PDF/A layer (OCRmyPDF) | Native | Moderate–Heavy | Apache 2.0 / MPL | **Optional future enhancement** for rotated P&ID labels and dense engineering drawings. |

> **Note on PyMuPDF Licensing:** PyMuPDF is AGPL v3. For commercial proprietary SaaS redistribution, either obtain a commercial license from Artifex or swap the PDF text layer to `pypdf`/`pdfminer.six` (MIT).

---

### B. RAG & Retrieval Architecture

We compared basic vector-only RAG against production hybrid engineering retrieval:

| Technique | Engineering Fit | Decision |
| :--- | :--- | :--- |
| Vector-only RAG | Poor on exact equipment tags (`P-101A`, `PSV-401`, `4"-CS-150`), drawing numbers, and standards (`API 650`). | **Insufficient alone** |
| **BM25 / FTS5 Keyword Search** | Excellent on exact tag IDs, material codes, acronyms, and line numbers. | **Selected** |
| **Semantic Dense Retrieval** | Captures conceptual intent and paraphrases (e.g., "pump discharge limit" ↔ "maximum outlet pressure"). | **Selected** |
| **Hybrid Fusion (RRF, k=60)** | Combines dense + BM25 + exact engineering-tag boosts robustly without brittle score normalization. | **Selected** |
| **Metadata Filtering** | Scopes searches by document, type, project, section, page, or drawing number. | **Selected** |
| **Contextual / Sibling Expansion** | Pulls neighboring table rows or adjacent chunks within the same section/page to preserve engineering context. | **Selected** |
| **Multi-signal Reranking** | Re-scores fused candidates on query-term coverage, exact-tag match, numeric/unit overlap, and heading match. | **Selected** |
| **Source Validator (Post-Generation)** | Verifies every cited `document_id`, `page_number`, and snippet exists in retrieved context; detects cross-doc conflicts. | **Selected** |

---

### C. Embedding Models & LLM APIs (Verified Pricing & Free-Tier Rules)

Official documentation verified as of research date:

| Provider / Model | Classification | Free Tier? | Paid Pricing | Privacy / Data Policy | Notes |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Google Gemini Developer API (`gemini-2.5-flash` / `gemini-3.6-flash`)** | Free tier with limits / Paid | **Yes** (rate-limited RPM/RPD via AI Studio, no credit card) | ~$0.25–$0.75 / 1M input (varies by model) | **Free tier data may be used by Google to improve products.** Paid tier does not train on customer data. | **Supported as optional provider** (`GEMINI_API_KEY`). Do NOT send confidential customer docs on the free tier. |
| **Google `gemini-embedding-001`** | Free tier with limits / Paid | **Yes** (rate-limited) | $0.15 / 1M input tokens | Same free/paid tier privacy rules | 2,048 token limit, MRL dimensions (768/1536/3072), 100+ languages. |
| **Ollama (Local LLMs: Llama 3.2, Qwen2.5, Mistral, Nomic-embed)** | **Free & locally executable** | Unlimited (local hardware) | $0 | **100% private / on-premise** | **Supported as optional provider** (`OLLAMA_BASE_URL`). Ideal for confidential engineering docs. |
| **Sentence Transformers (`all-MiniLM-L6-v2` / `BAAI/bge-small-en-v1.5`)** | **Fully open source / local** | Unlimited | $0 | **100% private / on-premise** | Supported when `sentence-transformers` is installed (`EMBEDDING_PROVIDER=sentence-transformers`). |
| **Built-in Local Extractive Synthesizer + Local TF-IDF/Hashing Dense Vectorizer** | **Fully open source / zero-key** | Unlimited | $0 | **100% private / offline** | **Default zero-key mode.** Guarantees the platform is genuinely operational out-of-the-box without external credentials. |

---

### D. Vector Database & Storage

| Option | Form Factor | BM25 / Keyword | Operational Overhead | Verdict |
| :--- | :--- | :--- | :--- | :--- |
| **SQLite + FTS5 + NumPy Dense Index** | Single local file | Native **FTS5 (BM25)** | Zero | **Selected (Default local mode)** — scales cleanly for 10,000 pages (~25k–50k chunks), zero setup, fully transactional. |
| **PostgreSQL + pgvector + `tsvector` GIN** | Relational DB server | Native `tsvector` + GIN | Low–Medium | **Selected (Production Docker profile)** — configured via `DATABASE_URL` and `docker-compose.yml`. |
| **Qdrant** | Dedicated Rust server | Native sparse vectors | Medium | Good future upgrade beyond 500k+ chunks. |
| **ChromaDB** | Embedded / server | Weak native BM25 | Low | Not selected — lacks mature native hybrid BM25 search. |

---

### E. Backend & Frontend Stack

- **Backend:** Python 3.12 + **FastAPI** + **SQLAlchemy 2.0** + **Pydantic v2** + **uvicorn**.
- **Background Processing:** Async thread-pool worker queue backed by persistent DB `processing_jobs` table (no mandatory Redis dependency for local execution; upgradeable to Celery/ARQ + Redis).
- **Authentication & Security:** JWT (`HS256`) + `PBKDF2-HMAC-SHA256` password hashing (stdlib, zero native wheel friction on Windows), RBAC (`admin`, `engineer`, `viewer`), audit logs, magic-byte upload validation, UUID file storage outside web root.
- **Frontend:** **React + TypeScript + Vite + Tailwind CSS + Lucide Icons** with a Linear/Vercel/Notion-inspired enterprise aesthetic and split-screen source document viewer.

---

## 2. Recommended Architecture Summary

```text
Upload → Validate (Ext/MIME/Magic/Size/SHA-256) → Store (UUID Vault)
  → Classify & Route (PDF | DOCX | XLSX | PPTX | Drawing/Image | Text)
  → Format-Specific Extraction (+ Tesseract OCR on scanned pages only)
  → Structure & Metadata Preservation (Page, Section, Table, Sheet, Cell, Slide, Tags)
  → Hierarchical Chunking → Dual Indexing (FTS5 BM25 + Dense Vector Store)
  → User Question → Query Understanding (Tag/Code Detection + Intent)
  → Hybrid Retrieval (BM25 + Dense + Tag Boost + Metadata Filter + RRF)
  → Reranking + Contextual Sibling Expansion
  → Grounded Answer Generation (Gemini | Ollama | Local Extractive)
  → Source Validation & Conflict Detection → Clickable Page-Level Citations
```

## 3. Known Limitations & Trade-offs

1. **P&ID / PFD Schematic Topology:** Regex + OCR extracts equipment tags, instrument tags, line numbers, and drawing numbers accurately where text is legible, **but cannot reliably infer pipe flow direction or valve topology from raster lines alone**. The UI explicitly flags this limitation and surfaces the original drawing for human verification.
2. **Gemini Free Tier Privacy:** Do not send confidential engineering documents to the Gemini Free Tier API because Google may use free-tier inputs to improve models. Use Ollama, local extractive mode, or a paid enterprise API tier for confidential data.
3. **Default Zero-Key Synthesis:** Without `GEMINI_API_KEY` or `OLLAMA_BASE_URL`, the Local Extractive Synthesizer answers strictly from retrieved evidence sentences and tables — maximizing faithfulness and zero hallucination, though less conversational than a frontier LLM.
4. **Vector Scale:** SQLite + in-memory/serialized NumPy cosine index is fast for 10,000 pages (~20k–50k chunks). Beyond ~250k chunks, deploy the included PostgreSQL + `pgvector` profile or migrate vectors to Qdrant.
