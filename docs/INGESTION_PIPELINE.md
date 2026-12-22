# Ingestion Pipeline

## Stages
1. **Validation**: Extension allowlist, non-empty check, max file size, magic-byte signature verification (prevents spoofed/corrupted binary uploads), and SHA-256 deduplication.
2. **Vault Storage**: Saved outside any public web root using a UUID storage key.
3. **Classification**: Automatic tagging as `technical_report`, `specification`, `calculation_workbook`, `presentation`, `pid_drawing`, `pfd_drawing`, `engineering_drawing`, or `manual`.
4. **Format-Specific Extraction**:
   - **PDF**: `PyMuPDF` page-boundary text, font-size heading detection, embedded image extraction, and `pdfplumber` structured table reconstruction.
   - **Scanned Pages & Drawings**: Automatic Tesseract OCR v5.5 applied **only** when a page has sparse native text (`< 60 chars`) or is classified as a drawing/P&ID with low text. Captures mean OCR confidence (`0.0–1.0`).
   - **DOCX**: `python-docx` preserving heading hierarchy, paragraphs, tables, and embedded images.
   - **XLSX / XLSM**: Dual-pass `openpyxl` (`data_only=False` for formulas + `data_only=True` for calculated values), preserving sheet names, cell coordinates, ranges, and unit hints.
   - **PPTX**: `python-pptx` preserving slide numbers, titles, text blocks, speaker notes, tables, and embedded images.
5. **Structure-Aware Chunking**: Respects page boundaries and never splits structured tables mid-row. Extracts deterministic engineering tags (equipment, instrument, line numbers, drawing IDs, standards) per chunk.
6. **Dual Indexing**: Persists embeddings + populates SQLite FTS5 (`chunks_fts`) with hyphen/dot-preserving tokenizer so tags like `P-101A` and `ASME B31.3` remain exact-match searchable.
