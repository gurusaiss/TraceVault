from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from app.core.config import get_settings
from app.services.ingestion.tag_extractor import extract_engineering_tags
from app.services.ingestion.types import ParsedDocument

settings = get_settings()


@dataclass
class ChunkDraft:
    chunk_index: int
    content: str
    content_type: str  # text | table | sheet | slide | drawing
    page_number: int
    section_heading: Optional[str] = None
    subsection: Optional[str] = None
    slide_number: Optional[int] = None
    sheet_name: Optional[str] = None
    cell_range: Optional[str] = None
    table_id: Optional[str] = None
    figure_id: Optional[str] = None
    extraction_method: str = "native"
    ocr_confidence: Optional[float] = None
    engineering_tags: list[str] = field(default_factory=list)
    token_estimate: int = 0


def _split_text_with_overlap(text: str, max_chars: int, overlap: int) -> list[str]:
    text = text.strip()
    if not text:
        return []
    if len(text) <= max_chars:
        return [text]

    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    chunks: list[str] = []
    current = ""

    for para in paragraphs:
        if len(para) > max_chars:
            if current:
                chunks.append(current.strip())
                current = ""
            # Hard split long paragraph along sentence/whitespace boundary
            start = 0
            while start < len(para):
                end = min(len(para), start + max_chars)
                if end < len(para):
                    space_idx = para.rfind(" ", start + max_chars // 2, end)
                    if space_idx > start:
                        end = space_idx
                piece = para[start:end].strip()
                if piece:
                    chunks.append(piece)
                start = max(end - overlap, end) if end >= len(para) else max(start + 1, end - overlap)
            continue

        candidate = f"{current}\n\n{para}".strip() if current else para
        if len(candidate) <= max_chars:
            current = candidate
        else:
            if current:
                chunks.append(current.strip())
            tail = current[-overlap:].strip() if overlap > 0 and current else ""
            current = f"{tail}\n\n{para}".strip() if tail else para

    if current.strip():
        chunks.append(current.strip())
    return chunks


def build_chunks(parsed: ParsedDocument, document_type: str = "technical_report") -> list[ChunkDraft]:
    """Build structure-aware chunks preserving page boundaries, tables, sheets, slides, and tags."""
    max_chars = settings.CHUNK_SIZE_CHARS
    overlap = settings.CHUNK_OVERLAP_CHARS
    drafts: list[ChunkDraft] = []
    idx = 0

    for page in parsed.pages:
        if page.sheet_name:
            ctype = "sheet"
        elif page.slide_number is not None:
            ctype = "slide"
        elif document_type in {"pid_drawing", "pfd_drawing", "engineering_drawing"}:
            ctype = "drawing"
        else:
            ctype = "text"

        pieces = _split_text_with_overlap(page.text_content, max_chars=max_chars, overlap=overlap)
        for piece in pieces:
            tags = extract_engineering_tags(piece)
            drafts.append(
                ChunkDraft(
                    chunk_index=idx,
                    content=piece,
                    content_type=ctype,
                    page_number=page.page_number,
                    section_heading=page.section_heading,
                    slide_number=page.slide_number,
                    sheet_name=page.sheet_name,
                    extraction_method=page.extraction_method,
                    ocr_confidence=page.ocr_confidence,
                    engineering_tags=tags,
                    token_estimate=max(1, len(piece) // 4),
                )
            )
            idx += 1

    # Add dedicated table chunks so tables are never cut mid-row and retain table_ref + cell_range
    for tbl in parsed.tables:
        if not tbl.markdown:
            continue
        header_context = f"Table {tbl.table_ref}"
        if tbl.title:
            header_context += f" — {tbl.title}"
        if tbl.sheet_name:
            header_context += f" (Sheet: {tbl.sheet_name}"
            if tbl.cell_range:
                header_context += f", Range: {tbl.cell_range}"
            header_context += ")"

        table_text = f"{header_context}\n{tbl.markdown}"
        if len(table_text) > max_chars * 2:
            table_text = table_text[: max_chars * 2] + "\n... (table truncated for chunk index; see Source Explorer for full table)"

        drafts.append(
            ChunkDraft(
                chunk_index=idx,
                content=table_text,
                content_type="table",
                page_number=tbl.page_number,
                section_heading=tbl.title,
                sheet_name=tbl.sheet_name,
                cell_range=tbl.cell_range,
                table_id=tbl.table_ref,
                extraction_method="structured_table",
                engineering_tags=extract_engineering_tags(table_text),
                token_estimate=max(1, len(table_text) // 4),
            )
        )
        idx += 1

    return drafts
