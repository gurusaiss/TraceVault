# Known Limitations & Future Roadmap

## Current Limitations
1. **Schematic Topology in P&IDs / PFDs**: OCR and tag extraction identify legible labels, equipment tags, instrument tags, line numbers, and drawing numbers, but **cannot reliably infer pipe flow direction, valve states, or schematic connectivity** from raster geometry alone. Always inspect the original drawing in the viewer.
2. **Zero-Key Extractive Mode vs Frontier LLM**: Without `GEMINI_API_KEY` or `OLLAMA_BASE_URL`, answers are synthesized verbatim from the highest-scoring evidence sentences to guarantee zero hallucination. They are highly accurate and traceable, though less fluent than a generative LLM.
3. **Legacy Binary Office Formats (`.doc`, `.xls`, `.ppt`)**: Modern OOXML formats (`.docx`, `.xlsx`, `.xlsm`, `.pptx`) are supported natively. Convert legacy binary formats via LibreOffice headless before ingestion.
4. **Scale Beyond 250k Chunks**: Default SQLite + FTS5 + NumPy cosine scan handles ~10,000 pages comfortably. For multi-million-chunk archives, deploy with PostgreSQL + `pgvector` or Qdrant.

## Future Roadmap
- Add `Docling` / `TableFormer` optional GPU profile for borderless scanned tables.
- Add rotated-text OCR (`PaddleOCR`) and vision-LLM symbol detection for P&IDs.
- Add Celery/ARQ + Redis worker scaling for multi-node batch ingestion.
- Add cross-encoder neural reranking (`BAAI/bge-reranker-base`).
