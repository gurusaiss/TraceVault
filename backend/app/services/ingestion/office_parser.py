from __future__ import annotations

import csv
import io
import logging
import re
from pathlib import Path
from typing import Callable, Optional

from app.services.ingestion.types import (
    ExtractedFigure,
    ExtractedPage,
    ExtractedTable,
    ParsedDocument,
    rows_to_markdown,
)

logger = logging.getLogger(__name__)

_UNIT_HINT_RE = re.compile(
    r"\(([^)]*(?:bar|psi|kpa|mpa|°c|°f|deg|k|m3/h|gpm|l/min|kg/h|t/h|mm|cm|m|in|ft|kw|mw|hp|v|a|hz|%|ppm|mg/l)[^)]*)\)",
    re.IGNORECASE,
)


def parse_docx(
    file_path: Path,
    progress_cb: Optional[Callable[[int, int, int, str], None]] = None,
) -> ParsedDocument:
    """Parse DOCX preserving Heading 1-6 hierarchy, paragraphs, tables, and embedded images."""
    from docx import Document as DocxDocument
    from docx.oxml.text.paragraph import CT_P
    from docx.oxml.table import CT_Tbl
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    doc = DocxDocument(str(file_path))
    result = ParsedDocument()
    props = doc.core_properties
    result.metadata = {
        "title": props.title or "",
        "author": props.author or "",
        "subject": props.subject or "",
    }

    sections: list[tuple[Optional[str], list[str]]] = []
    current_heading: Optional[str] = "Document Overview"
    current_lines: list[str] = []
    table_counter = 0

    def _flush_section():
        nonlocal current_lines
        if current_lines:
            sections.append((current_heading, current_lines))
            current_lines = []

    for child in doc.element.body.iterchildren():
        if isinstance(child, CT_P):
            para = Paragraph(child, doc)
            text = para.text.strip()
            if not text:
                continue
            style_name = (para.style.name if para.style else "").lower()
            if style_name.startswith("heading") or style_name == "title":
                _flush_section()
                current_heading = text
                current_lines.append(f"## {text}")
            else:
                current_lines.append(text)
        elif isinstance(child, CT_Tbl):
            tbl = Table(child, doc)
            raw_rows = [[c.text.replace("\n", " ").strip() for c in row.cells] for row in tbl.rows]
            if not raw_rows:
                continue
            headers = raw_rows[0]
            rows = raw_rows[1:] if len(raw_rows) > 1 else []
            md = rows_to_markdown(headers, rows)
            table_counter += 1
            page_idx = max(1, len(sections) + 1)
            result.tables.append(
                ExtractedTable(
                    page_number=page_idx,
                    table_ref=f"T-{table_counter:03d}",
                    title=current_heading or f"Table {table_counter}",
                    headers=headers,
                    rows=rows,
                    markdown=md,
                )
            )
            current_lines.append(f"\n[Table T-{table_counter:03d}]\n{md}\n")

    _flush_section()

    if not sections:
        sections = [("Document Content", ["(No extractable text found in DOCX)"])]

    total = len(sections)
    for i, (heading, lines) in enumerate(sections, start=1):
        result.pages.append(
            ExtractedPage(
                page_number=i,
                label=f"Section {i}",
                text_content="\n\n".join(lines),
                section_heading=heading,
                extraction_method="python-docx",
            )
        )
        if progress_cb:
            progress_cb(i, total, 0, f"Extracted section {i}/{total}")

    # Extract embedded images
    fig_counter = 0
    for rel in doc.part.rels.values():
        if "image" in rel.target_ref and hasattr(rel, "target_part"):
            try:
                blob = rel.target_part.blob
                ext = Path(rel.target_ref).suffix.lower() or ".png"
                fig_counter += 1
                result.figures.append(
                    ExtractedFigure(
                        page_number=1,
                        figure_ref=f"FIG-{fig_counter:03d}",
                        image_bytes=blob,
                        ext=ext,
                        mime_type=rel.target_part.content_type or "image/png",
                        caption=f"Embedded DOCX image {fig_counter}",
                    )
                )
            except Exception:
                continue

    return result


def parse_xlsx(
    file_path: Path,
    progress_cb: Optional[Callable[[int, int, int, str], None]] = None,
) -> ParsedDocument:
    """Dual-pass XLSX parser preserving sheets, cell coordinates, formulas, values, headers, and units."""
    import openpyxl

    wb_formulas = openpyxl.load_workbook(str(file_path), data_only=False, read_only=False)
    wb_values = openpyxl.load_workbook(str(file_path), data_only=True, read_only=False)

    result = ParsedDocument()
    result.metadata = {
        "workbook": file_path.name,
        "sheet_names": wb_formulas.sheetnames,
        "sheet_count": len(wb_formulas.sheetnames),
    }

    total_sheets = len(wb_formulas.sheetnames)
    table_counter = 0

    try:
        for s_idx, sheet_name in enumerate(wb_formulas.sheetnames, start=1):
            ws_f = wb_formulas[sheet_name]
            ws_v = wb_values[sheet_name]

            max_row = min(ws_f.max_row or 0, 500)
            max_col = min(ws_f.max_column or 0, 40)

            rows_text: list[list[str]] = []
            formulas_list: list[dict[str, str]] = []
            non_empty_rows: list[tuple[int, list[str]]] = []
            units_detected: list[str] = []

            for r in range(1, max_row + 1):
                row_vals: list[str] = []
                has_val = False
                for c in range(1, max_col + 1):
                    cell_f = ws_f.cell(row=r, column=c)
                    cell_v = ws_v.cell(row=r, column=c)
                    raw_f = cell_f.value
                    raw_v = cell_v.value
                    coord = cell_f.coordinate

                    if isinstance(raw_f, str) and raw_f.startswith("="):
                        val_str = "" if raw_v is None else str(raw_v)
                        formulas_list.append({"cell": coord, "formula": raw_f, "value": val_str})
                        display = f"{val_str} [formula: {raw_f}]" if val_str else f"[formula: {raw_f}]"
                        row_vals.append(display)
                        has_val = True
                    elif raw_v is not None:
                        s_val = str(raw_v).strip()
                        if s_val:
                            has_val = True
                            for um in _UNIT_HINT_RE.findall(s_val):
                                if um not in units_detected:
                                    units_detected.append(um)
                        row_vals.append(s_val)
                    else:
                        row_vals.append("")

                if has_val:
                    non_empty_rows.append((r, row_vals))
                    rows_text.append(row_vals)

            if not non_empty_rows:
                result.pages.append(
                    ExtractedPage(
                        page_number=s_idx,
                        label=f"Sheet: {sheet_name}",
                        text_content=f"Worksheet '{sheet_name}' contains no populated cells.",
                        section_heading=sheet_name,
                        extraction_method="openpyxl",
                        sheet_name=sheet_name,
                    )
                )
                continue

            # Trim trailing empty columns
            last_col = 0
            for _, rv in non_empty_rows:
                for ci in range(len(rv) - 1, -1, -1):
                    if rv[ci]:
                        last_col = max(last_col, ci + 1)
                        break
            trimmed_rows = [rv[:last_col] for _, rv in non_empty_rows]

            first_row_num = non_empty_rows[0][0]
            last_row_num = non_empty_rows[-1][0]
            end_col_letter = openpyxl.utils.get_column_letter(max(1, last_col))
            cell_range = f"A{first_row_num}:{end_col_letter}{last_row_num}"

            headers = trimmed_rows[0]
            data_rows = trimmed_rows[1:] if len(trimmed_rows) > 1 else []
            md = rows_to_markdown(headers, data_rows[:150])

            table_counter += 1
            result.tables.append(
                ExtractedTable(
                    page_number=s_idx,
                    table_ref=f"T-{table_counter:03d}",
                    title=f"Sheet: {sheet_name} ({cell_range})",
                    sheet_name=sheet_name,
                    cell_range=cell_range,
                    headers=headers,
                    rows=data_rows[:200],
                    formulas=formulas_list[:200],
                    markdown=md,
                )
            )

            parts = [
                f"Workbook: {file_path.name}",
                f"Worksheet: {sheet_name}",
                f"Cell Range: {cell_range}",
            ]
            if units_detected:
                parts.append(f"Detected Units: {', '.join(units_detected[:15])}")
            parts.append(md)

            if formulas_list:
                f_lines = [f"- {f['cell']}: {f['formula']} => {f['value']}" for f in formulas_list[:60]]
                parts.append("Key Formulas:\n" + "\n".join(f_lines))

            result.pages.append(
                ExtractedPage(
                    page_number=s_idx,
                    label=f"Sheet: {sheet_name}",
                    text_content="\n\n".join(parts),
                    section_heading=f"{sheet_name} ({cell_range})",
                    extraction_method="openpyxl_dual_pass",
                    sheet_name=sheet_name,
                )
            )

            if progress_cb:
                progress_cb(s_idx, total_sheets, 0, f"Extracted sheet '{sheet_name}' ({s_idx}/{total_sheets})")
    finally:
        wb_formulas.close()
        wb_values.close()

    return result


def parse_pptx(
    file_path: Path,
    progress_cb: Optional[Callable[[int, int, int, str], None]] = None,
) -> ParsedDocument:
    """Parse PowerPoint preserving slide number, title, text blocks, speaker notes, tables, and images."""
    from pptx import Presentation

    prs = Presentation(str(file_path))
    result = ParsedDocument()
    total = len(prs.slides)
    result.metadata = {
        "slide_count": total,
        "title": prs.core_properties.title or "",
        "author": prs.core_properties.author or "",
    }

    table_counter = 0
    fig_counter = 0

    for idx, slide in enumerate(prs.slides, start=1):
        title = ""
        if slide.shapes.title and slide.shapes.title.text:
            title = slide.shapes.title.text.strip()

        text_blocks: list[str] = []
        if title:
            text_blocks.append(f"Slide {idx}: {title}")

        for shape in slide.shapes:
            if shape.has_text_frame:
                txt = shape.text_frame.text.strip()
                if txt and txt != title:
                    text_blocks.append(txt)
            if shape.has_table:
                tbl = shape.table
                raw_rows = [[c.text.replace("\n", " ").strip() for c in row.cells] for row in tbl.rows]
                if raw_rows:
                    headers = raw_rows[0]
                    rows = raw_rows[1:] if len(raw_rows) > 1 else []
                    md = rows_to_markdown(headers, rows)
                    table_counter += 1
                    result.tables.append(
                        ExtractedTable(
                            page_number=idx,
                            table_ref=f"T-{table_counter:03d}",
                            title=title or f"Slide {idx} Table",
                            headers=headers,
                            rows=rows,
                            markdown=md,
                        )
                    )
                    text_blocks.append(f"[Table T-{table_counter:03d}]\n{md}")
            if shape.shape_type == 13:  # PICTURE
                try:
                    img = shape.image
                    fig_counter += 1
                    ext = f".{img.ext.lower()}" if img.ext else ".png"
                    result.figures.append(
                        ExtractedFigure(
                            page_number=idx,
                            figure_ref=f"FIG-{fig_counter:03d}",
                            image_bytes=img.blob,
                            ext=ext,
                            mime_type=img.content_type or "image/png",
                            caption=f"Slide {idx} image: {title}".strip(),
                        )
                    )
                except Exception:
                    continue

        if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
            notes = slide.notes_slide.notes_text_frame.text.strip()
            if notes:
                text_blocks.append(f"[Speaker Notes]\n{notes}")

        result.pages.append(
            ExtractedPage(
                page_number=idx,
                label=f"Slide {idx}",
                text_content="\n\n".join(text_blocks) or f"Slide {idx} (no extractable text)",
                section_heading=title or f"Slide {idx}",
                extraction_method="python-pptx",
                slide_number=idx,
            )
        )

        if progress_cb:
            progress_cb(idx, total, 0, f"Extracted slide {idx}/{total}")

    return result


def parse_text_or_csv(file_path: Path, ext: str) -> ParsedDocument:
    raw = file_path.read_text(encoding="utf-8", errors="replace")
    result = ParsedDocument()
    if ext == ".csv":
        reader = list(csv.reader(io.StringIO(raw)))
        if reader:
            headers = reader[0]
            rows = reader[1:250]
            md = rows_to_markdown(headers, rows)
            result.tables.append(
                ExtractedTable(
                    page_number=1,
                    table_ref="T-001",
                    title=file_path.name,
                    headers=headers,
                    rows=rows,
                    markdown=md,
                )
            )
            result.pages.append(
                ExtractedPage(
                    page_number=1,
                    label="Table 1",
                    text_content=md,
                    section_heading=file_path.name,
                    extraction_method="csv_parser",
                )
            )
            return result

    result.pages.append(
        ExtractedPage(
            page_number=1,
            label="Page 1",
            text_content=raw,
            section_heading=file_path.name,
            extraction_method="plain_text",
        )
    )
    return result
