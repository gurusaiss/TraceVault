from __future__ import annotations

import logging
from pathlib import Path
from typing import Callable, Optional

from PIL import Image

from app.core.config import get_settings
from app.services.ingestion.tag_extractor import extract_drawing_number, extract_engineering_tags
from app.services.ingestion.types import ExtractedFigure, ExtractedPage, ParsedDocument, run_tesseract_ocr

logger = logging.getLogger(__name__)
settings = get_settings()


def parse_engineering_drawing(
    file_path: Path,
    progress_cb: Optional[Callable[[int, int, int, str], None]] = None,
) -> ParsedDocument:
    """Dedicated pathway for raster engineering drawings, P&IDs, PFDs, and scanned schematics."""
    result = ParsedDocument()
    data = file_path.read_bytes()

    with Image.open(file_path) as img:
        width, height = img.size
        mime = Image.MIME.get(img.format or "", "image/png")

    ocr_text = ""
    ocr_conf: Optional[float] = None
    if settings.OCR_ENABLED and settings.tesseract_available:
        ocr_text, ocr_conf = run_tesseract_ocr(data)
        if ocr_text:
            result.ocr_pages_count = 1
            result.avg_ocr_confidence = ocr_conf

    tags = extract_engineering_tags(ocr_text)
    drawing_no = extract_drawing_number(ocr_text, file_path.name)

    lines = [
        f"Engineering Drawing / Diagram: {file_path.name}",
        f"Resolution: {width}x{height} px",
    ]
    if drawing_no:
        lines.append(f"Detected Drawing Number: {drawing_no}")
    if tags:
        lines.append(f"Detected Tags / Standards: {', '.join(tags)}")
    lines.append(
        "Interpretation Notice: Automated OCR and tag extraction identify legible text labels only. "
        "Pipe flow direction, valve states, and schematic connectivity must be visually verified on the original drawing."
    )
    if ocr_text:
        lines.append(f"\n[OCR Extracted Text]\n{ocr_text}")

    result.figures.append(
        ExtractedFigure(
            page_number=1,
            figure_ref="FIG-001",
            image_bytes=data,
            ext=file_path.suffix.lower() or ".png",
            mime_type=mime,
            width=width,
            height=height,
            caption=f"Original drawing: {file_path.name}",
            ocr_text=ocr_text,
            detected_tags=tags,
        )
    )

    result.pages.append(
        ExtractedPage(
            page_number=1,
            label="Drawing 1",
            text_content="\n".join(lines),
            section_heading=drawing_no or file_path.name,
            extraction_method="tesseract_ocr_drawing" if ocr_text else "image_metadata_only",
            ocr_confidence=ocr_conf,
            is_scanned=True,
            width=float(width),
            height=float(height),
        )
    )

    result.metadata = {
        "width": width,
        "height": height,
        "drawing_number": drawing_no,
        "detected_tags_count": len(tags),
        "schematic_uncertainty": True,
    }

    if progress_cb:
        progress_cb(1, 1, result.ocr_pages_count, "Processed engineering drawing")

    return result
