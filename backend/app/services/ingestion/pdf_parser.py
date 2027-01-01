from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import Callable, Optional

import fitz  # PyMuPDF

from app.core.config import get_settings
from app.services.ingestion.tag_extractor import extract_engineering_tags
from app.services.ingestion.types import (
    ExtractedFigure,
    ExtractedPage,
    ExtractedTable,
    ParsedDocument,
    rows_to_markdown,
    run_tesseract_ocr,
)

logger = logging.getLogger(__name__)
settings = get_settings()

_HEADING_NUM_RE = re.compile(r"^\s*\d+(?:\.\d+){0,3}\s+[A-Z][^\n]{2,100}$")


def _extract_image_as_png(doc: fitz.Document, xref: int) -> tuple[bytes, int, int] | None:
    """Extract any PDF image xref (including JPX, JBIG2, CMYK, CCITT) and convert to browser-safe RGB PNG."""
    try:
        pix = fitz.Pixmap(doc, xref)
        # Convert non-RGB/Gray colorspaces (e.g. CMYK, ICC, Separation) to standard RGB
        if pix.n - pix.alpha > 3:
            pix = fitz.Pixmap(fitz.csRGB, pix)
        elif pix.alpha:
            pix = fitz.Pixmap(fitz.csRGB, pix)
        w, h = pix.width, pix.height
        if w < 80 or h < 60:
            return None
        return pix.tobytes("png"), w, h
    except Exception:
        # Fallback via extract_image + Pillow conversion
        try:
            import io
            from PIL import Image

            base_img = doc.extract_image(xref)
            raw = base_img.get("image")
            if not raw:
                return None
            with Image.open(io.BytesIO(raw)) as im:
                if im.width < 80 or im.height < 60:
                    return None
                rgb = im.convert("RGB")
                buf = io.BytesIO()
                rgb.save(buf, format="PNG")
                return buf.getvalue(), rgb.width, rgb.height
        except Exception:
            return None


def _detect_heading_from_blocks(page: fitz.Page) -> Optional[str]:
    """Identify the most prominent heading on a page using font-size heuristics."""
    try:
        blocks = page.get_text("dict").get("blocks", [])
    except Exception:
        return None

    sizes: list[float] = []
    candidates: list[tuple[float, str]] = []
    for b in blocks:
        if b.get("type") != 0:
            continue
        for line in b.get("lines", []):
            line_text = "".join(s.get("text", "") for s in line.get("spans", [])).strip()
            if not line_text or len(line_text) < 3 or len(line_text) > 120:
                continue
            max_sz = max((float(s.get("size", 10.0)) for s in line.get("spans", [])), default=10.0)
            is_bold = any("bold" in (s.get("font", "").lower()) or (s.get("flags", 0) & 16) for s in line.get("spans", []))
            sizes.append(max_sz)
            if is_bold or _HEADING_NUM_RE.match(line_text):
                candidates.append((max_sz + (1.2 if is_bold else 0.0), line_text))

    if not candidates:
        return None
    median_sz = sorted(sizes)[len(sizes) // 2] if sizes else 10.0
    candidates.sort(key=lambda x: x[0], reverse=True)
    top_score, top_text = candidates[0]
    if top_score >= median_sz + 1.0 or _HEADING_NUM_RE.match(top_text):
        return top_text
    return None


def parse_pdf(
    file_path: Path,
    document_type: str = "technical_report",
    progress_cb: Optional[Callable[[int, int, int, str], None]] = None,
) -> ParsedDocument:
    """Parse PDF with PyMuPDF (text/headings/images/OCR) + pdfplumber (structured tables)."""
    result = ParsedDocument()
    doc = fitz.open(str(file_path))
    total_pages = len(doc)

    meta = doc.metadata or {}
    result.metadata = {
        "title": meta.get("title") or "",
        "author": meta.get("author") or "",
        "subject": meta.get("subject") or "",
        "creator": meta.get("creator") or "",
        "producer": meta.get("producer") or "",
        "page_count": total_pages,
    }

    ocr_confs: list[float] = []
    fig_counter = 0
    table_counter = 0
    last_heading: Optional[str] = None

    # Open pdfplumber for structured table extraction
    plumber_doc = None
    try:
        import pdfplumber
        plumber_doc = pdfplumber.open(str(file_path))
    except Exception as exc:
        logger.warning("pdfplumber unavailable or failed to open %s: %s", file_path.name, exc)

    try:
        for idx in range(total_pages):
            page_num = idx + 1
            page = doc[idx]
            rect = page.rect
            native_text = (page.get_text("text") or "").strip()
            heading = _detect_heading_from_blocks(page) or last_heading
            if heading:
                last_heading = heading

            is_scanned = len(native_text) < settings.SCANNED_PAGE_CHAR_THRESHOLD
            extraction_method = "pymupdf"
            ocr_conf: Optional[float] = None
            final_text = native_text

            # Apply OCR ONLY when page appears scanned/low-text or is an engineering drawing with sparse text
            should_ocr = settings.OCR_ENABLED and settings.tesseract_available and (
                is_scanned or (document_type in {"pid_drawing", "pfd_drawing", "engineering_drawing"} and len(native_text) < 250)
            )
            if should_ocr:
                pix = page.get_pixmap(dpi=settings.OCR_DPI, colorspace=fitz.csRGB)
                img_bytes = pix.tobytes("png")
                ocr_text, ocr_conf = run_tesseract_ocr(img_bytes)
                if ocr_text:
                    if is_scanned:
                        final_text = ocr_text
                        extraction_method = "tesseract_ocr"
                    else:
                        final_text = f"{native_text}\n\n[OCR Extracted Annotations]\n{ocr_text}".strip()
                        extraction_method = "pymupdf+tesseract_ocr"
                    result.ocr_pages_count += 1
                    if ocr_conf is not None:
                        ocr_confs.append(ocr_conf)

            # For drawings/P&IDs or scanned pages, save page preview image as figure
            if document_type in {"pid_drawing", "pfd_drawing", "engineering_drawing"} or is_scanned:
                try:
                    pix = page.get_pixmap(dpi=150, colorspace=fitz.csRGB)
                    fig_counter += 1
                    result.figures.append(
                        ExtractedFigure(
                            page_number=page_num,
                            figure_ref=f"FIG-{fig_counter:03d}",
                            image_bytes=pix.tobytes("png"),
                            ext=".png",
                            mime_type="image/png",
                            width=pix.width,
                            height=pix.height,
                            caption=f"Page {page_num} rendered view ({document_type})",
                            ocr_text=final_text[:2000] if is_scanned else None,
                            detected_tags=extract_engineering_tags(final_text),
                        )
                    )
                except Exception as exc:
                    logger.debug("Could not render page %s preview: %s", page_num, exc)

            # Extract embedded raster images and convert ALL to browser-safe PNG
            if not is_scanned and len(result.figures) < 100:
                seen_xrefs: set[int] = set()
                for img_info in page.get_images(full=True)[:8]:
                    try:
                        xref = img_info[0]
                        if xref in seen_xrefs:
                            continue
                        seen_xrefs.add(xref)
                        converted = _extract_image_as_png(doc, xref)
                        if not converted:
                            continue
                        png_bytes, w, h = converted
                        fig_counter += 1
                        result.figures.append(
                            ExtractedFigure(
                                page_number=page_num,
                                figure_ref=f"FIG-{fig_counter:03d}",
                                image_bytes=png_bytes,
                                ext=".png",
                                mime_type="image/png",
                                width=w,
                                height=h,
                                caption=f"Embedded figure on page {page_num}",
                            )
                        )
                    except Exception:
                        continue

            # Extract structured tables with pdfplumber
            if plumber_doc is not None and idx < len(plumber_doc.pages):
                try:
                    raw_tables = plumber_doc.pages[idx].extract_tables() or []
                    for rt in raw_tables:
                        cleaned_rows = [
                            [str(c).replace("\n", " ").strip() if c is not None else "" for c in row]
                            for row in rt
                            if row and any((c is not None and str(c).strip()) for c in row)
                        ]
                        if len(cleaned_rows) < 2:
                            continue
                        headers = cleaned_rows[0]
                        data_rows = cleaned_rows[1:]
                        md = rows_to_markdown(headers, data_rows)
                        if md:
                            table_counter += 1
                            result.tables.append(
                                ExtractedTable(
                                    page_number=page_num,
                                    table_ref=f"T-{table_counter:03d}",
                                    title=heading or f"Table on Page {page_num}",
                                    headers=headers,
                                    rows=data_rows,
                                    markdown=md,
                                )
                            )
                except Exception as exc:
                    logger.debug("pdfplumber table extraction error on page %s: %s", page_num, exc)

            result.pages.append(
                ExtractedPage(
                    page_number=page_num,
                    label=f"Page {page_num}",
                    text_content=final_text,
                    section_heading=heading,
                    extraction_method=extraction_method,
                    ocr_confidence=ocr_conf,
                    is_scanned=is_scanned,
                    width=float(rect.width),
                    height=float(rect.height),
                )
            )

            if progress_cb:
                progress_cb(page_num, total_pages, result.ocr_pages_count, f"Extracted page {page_num}/{total_pages}")
    finally:
        if plumber_doc is not None:
            try:
                plumber_doc.close()
            except Exception:
                pass
        doc.close()

    if ocr_confs:
        result.avg_ocr_confidence = round(sum(ocr_confs) / len(ocr_confs), 3)

    return result
