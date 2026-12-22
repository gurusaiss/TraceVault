from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Optional

logger = logging.getLogger(__name__)


@dataclass
class ExtractedTable:
    page_number: int
    table_ref: str
    title: Optional[str] = None
    sheet_name: Optional[str] = None
    cell_range: Optional[str] = None
    headers: list[str] = field(default_factory=list)
    rows: list[list[str]] = field(default_factory=list)
    formulas: list[dict[str, str]] = field(default_factory=list)
    markdown: str = ""


@dataclass
class ExtractedFigure:
    page_number: int
    figure_ref: str
    image_bytes: bytes
    ext: str = ".png"
    mime_type: str = "image/png"
    width: int = 0
    height: int = 0
    caption: Optional[str] = None
    ocr_text: Optional[str] = None
    detected_tags: list[str] = field(default_factory=list)


@dataclass
class ExtractedPage:
    page_number: int
    label: str
    text_content: str
    section_heading: Optional[str] = None
    extraction_method: str = "native"
    ocr_confidence: Optional[float] = None
    is_scanned: bool = False
    width: Optional[float] = None
    height: Optional[float] = None
    sheet_name: Optional[str] = None
    slide_number: Optional[int] = None


@dataclass
class ParsedDocument:
    pages: list[ExtractedPage] = field(default_factory=list)
    tables: list[ExtractedTable] = field(default_factory=list)
    figures: list[ExtractedFigure] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    ocr_pages_count: int = 0
    avg_ocr_confidence: Optional[float] = None


def rows_to_markdown(headers: list[str], rows: list[list[str]]) -> str:
    """Convert tabular headers + rows to clean GitHub-Flavored Markdown."""
    if not headers and not rows:
        return ""
    col_count = max(
        len(headers) if headers else 0,
        max((len(r) for r in rows), default=0),
    )
    if col_count == 0:
        return ""

    def _pad(row: list[str]) -> list[str]:
        cleaned = [str(c if c is not None else "").replace("\n", " ").replace("|", "\\|").strip() for c in row]
        if len(cleaned) < col_count:
            cleaned.extend([""] * (col_count - len(cleaned)))
        return cleaned[:col_count]

    hdr = _pad(headers if headers else [f"Col {i+1}" for i in range(col_count)])
    lines = [
        "| " + " | ".join(hdr) + " |",
        "| " + " | ".join(["---"] * col_count) + " |",
    ]
    for r in rows:
        lines.append("| " + " | ".join(_pad(r)) + " |")
    return "\n".join(lines)


def run_tesseract_ocr(image_bytes: bytes) -> tuple[str, Optional[float]]:
    """Run Tesseract OCR on image bytes and return (text, mean_confidence_0_to_1)."""
    import io
    from PIL import Image
    import pytesseract

    from app.core.config import get_settings

    settings = get_settings()
    if settings.TESSERACT_CMD:
        pytesseract.pytesseract.tesseract_cmd = settings.TESSERACT_CMD

    try:
        img = Image.open(io.BytesIO(image_bytes))
        if img.mode not in ("RGB", "L"):
            img = img.convert("RGB")
        data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)
        words: list[str] = []
        confs: list[float] = []
        n = len(data.get("text", []))
        for i in range(n):
            txt = (data["text"][i] or "").strip()
            if txt:
                words.append(txt)
                try:
                    c = float(data["conf"][i])
                    if c >= 0:
                        confs.append(c)
                except (ValueError, TypeError):
                    pass
        full_text = pytesseract.image_to_string(img).strip()
        avg_conf = round(sum(confs) / len(confs) / 100.0, 3) if confs else None
        return full_text or " ".join(words), avg_conf
    except Exception as exc:
        logger.warning("Tesseract OCR failed: %s", exc)
        return "", None
