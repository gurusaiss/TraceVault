from __future__ import annotations

import io
from pathlib import Path

from PIL import Image, ImageDraw
from docx import Document as DocxDocument
import openpyxl
from pptx import Presentation
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas


def generate_sample_pdf(out_path: Path) -> None:
    c = canvas.Canvas(str(out_path), pagesize=letter)
    # Page 1
    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, 740, "1. Pump Station Design Specification")
    c.setFont("Helvetica", 11)
    c.drawString(50, 705, "Project: PRJ-2045 | Document: SPEC-101 Rev 2 | Standard: ASME B31.3")
    c.drawString(50, 675, "Centrifugal feed pump P-101A is designed for continuous slurry transfer service.")
    c.drawString(50, 650, "Design Pressure for P-101A: 16 bar. Normal Flow Rate: 240 m3/h.")
    c.drawString(50, 625, "Operating Temperature: 65 deg C. Discharge Line: 4\"-P-101-CS150.")
    c.drawString(50, 600, "Pressure transmitter PT-101 monitors the discharge header upstream of PSV-401.")
    c.showPage()
    # Page 2
    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, 740, "2. Relief & Safety Instrumentation")
    c.setFont("Helvetica", 11)
    c.drawString(50, 705, "Safety relief valve PSV-401 is set to lift at 18 bar to protect line 4\"-P-101-CS150.")
    c.drawString(50, 680, "Flow transmitter FT-205 provides high-low alarm interlocks to the DCS.")
    c.drawString(50, 655, "All flanged joints shall comply with API 610 and ASME B16.5 Class 150.")
    c.showPage()
    c.save()


def generate_conflicting_docx(out_path: Path) -> None:
    doc = DocxDocument()
    doc.add_heading("Process Review Addendum", level=1)
    doc.add_paragraph(
        "During the HAZOP review for PRJ-2045, vendor datasheet updates showed that centrifugal pump "
        "P-101A design pressure was revised to 20 bar under maximum shut-off conditions. "
        "Normal flow rate remains 240 m3/h."
    )
    doc.add_heading("Equipment Schedule Summary", level=2)
    table = doc.add_table(rows=3, cols=4)
    headers = ["Tag", "Description", "Design Pressure", "Standard"]
    rows = [
        ["P-101A", "Slurry Feed Pump", "20 bar", "API 610"],
        ["V-204", "Surge Receiver Vessel", "12 bar", "ASME Sec VIII"],
    ]
    for i, h in enumerate(headers):
        table.cell(0, i).text = h
    for r_idx, row in enumerate(rows, start=1):
        for c_idx, val in enumerate(row):
            table.cell(r_idx, c_idx).text = val
    doc.save(str(out_path))


def generate_calc_xlsx(out_path: Path) -> None:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Pump_Head_Calc"
    ws.append(["Parameter", "Tag", "Value", "Unit", "Notes"])
    ws.append(["Flow Rate", "P-101A", 240, "m3/h", "Design basis"])
    ws.append(["Total Dynamic Head", "P-101A", 52, "m", "Calculated"])
    ws.append(["Fluid Density", "P-101A", 1180, "kg/m3", "Slurry"])
    ws.append(["Hydraulic Power", "P-101A", "=ROUND((C2/3600)*C4*9.81*C3/1000,2)", "kW", "Formula retained"])
    ws.append(["Motor Rating", "M-101", 75, "kW", "IEC frame"])
    wb.save(str(out_path))


def generate_deck_pptx(out_path: Path) -> None:
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    slide.shapes.title.text = "PRJ-2045 Commissioning Readiness"
    body = slide.placeholders[1].text_frame
    body.text = "Heat exchanger E-301A hydrostatic test completed at 22 bar."
    p = body.add_paragraph()
    p.text = "Instrument loop checks verified for PT-101, FT-205, and LCV-203."
    slide.notes_slide.notes_text_frame.text = "Approved by lead mechanical engineer."
    prs.save(str(out_path))


def generate_pid_drawing_png(out_path: Path) -> None:
    img = Image.new("RGB", (900, 420), "white")
    d = ImageDraw.Draw(img)
    d.rectangle([30, 30, 870, 390], outline="black", width=3)
    d.text((50, 55), "DRAWING NO: PID-001-REV3", fill="black")
    d.text((50, 95), "TITLE: SLURRY TRANSFER SYSTEM", fill="black")
    d.text((50, 155), "EQUIPMENT: P-101A   V-204   E-301A", fill="black")
    d.text((50, 215), "INSTRUMENTS: PT-101   FT-205   PSV-401", fill="black")
    d.text((50, 275), "LINE: 4\"-P-101-CS150", fill="black")
    d.text((50, 335), "STANDARD: ASME B31.3", fill="black")
    img.save(str(out_path))


def generate_scanned_pdf(out_path: Path) -> None:
    """Create a genuine image-only PDF (zero native text layer) to test selective OCR."""
    img = Image.new("RGB", (1200, 500), "white")
    d = ImageDraw.Draw(img)
    d.text((60, 80), "SCANNED INSPECTION REPORT", fill="black")
    d.text((60, 150), "VESSEL V-204 HYDROTEST PRESSURE: 15 BAR", fill="black")
    d.text((60, 220), "INSPECTOR: MECHANICAL QA TEAM", fill="black")
    d.text((60, 290), "STANDARD: ASME SEC VIII DIV 1", fill="black")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)

    from reportlab.lib.utils import ImageReader
    c = canvas.Canvas(str(out_path), pagesize=(600, 250))
    c.drawImage(ImageReader(buf), 0, 0, width=600, height=250)
    c.showPage()
    c.save()


def generate_all(target_dir: Path) -> dict[str, Path]:
    target_dir.mkdir(parents=True, exist_ok=True)
    files = {
        "pdf": target_dir / "SPEC-101_Pump_Station_Design.pdf",
        "scanned_pdf": target_dir / "Scanned_Inspection_V204.pdf",
        "docx": target_dir / "HAZOP_Addendum_Rev1.docx",
        "xlsx": target_dir / "Pump_Head_Calculation.xlsx",
        "pptx": target_dir / "Commissioning_Readiness_Deck.pptx",
        "pid": target_dir / "PID-001_Slurry_Transfer.png",
    }
    generate_sample_pdf(files["pdf"])
    generate_scanned_pdf(files["scanned_pdf"])
    generate_conflicting_docx(files["docx"])
    generate_calc_xlsx(files["xlsx"])
    generate_deck_pptx(files["pptx"])
    generate_pid_drawing_png(files["pid"])
    return files
