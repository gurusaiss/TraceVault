from __future__ import annotations

import io
import logging
import tempfile
from pathlib import Path

from sqlalchemy.orm import Session

from app.models.models import Document, ProcessingJob, User
from app.services.ingestion.pipeline import process_document_job
from app.services.storage import classify_document_type, compute_sha256, save_to_vault

logger = logging.getLogger(__name__)


def _create_sample_files(target_dir: Path) -> list[Path]:
    from PIL import Image, ImageDraw
    from docx import Document as DocxDocument
    import openpyxl
    from pptx import Presentation
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas

    target_dir.mkdir(parents=True, exist_ok=True)
    created: list[Path] = []

    # 1. Digital PDF engineering spec
    pdf_path = target_dir / "SPEC-101_Pump_Station_Design.pdf"
    c = canvas.Canvas(str(pdf_path), pagesize=letter)
    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, 740, "1. Pump Station Design Specification")
    c.setFont("Helvetica", 11)
    c.drawString(50, 705, "Project: PRJ-2045 | Document: SPEC-101 Rev 2 | Standard: ASME B31.3")
    c.drawString(50, 675, "Centrifugal feed pump P-101A is designed for continuous slurry transfer service.")
    c.drawString(50, 650, "Design Pressure for P-101A: 16 bar. Normal Flow Rate: 240 m3/h.")
    c.drawString(50, 625, "Operating Temperature: 65 deg C. Discharge Line: 4\"-P-101-CS150.")
    c.drawString(50, 600, "Pressure transmitter PT-101 monitors the discharge header upstream of PSV-401.")
    c.showPage()
    c.setFont("Helvetica-Bold", 16)
    c.drawString(50, 740, "2. Relief & Safety Instrumentation")
    c.setFont("Helvetica", 11)
    c.drawString(50, 705, "Safety relief valve PSV-401 is set to lift at 18 bar to protect line 4\"-P-101-CS150.")
    c.drawString(50, 680, "Flow transmitter FT-205 provides high-low alarm interlocks to the DCS.")
    c.drawString(50, 655, "All flanged joints shall comply with API 610 and ASME B16.5 Class 150.")
    c.showPage()
    c.save()
    created.append(pdf_path)

    # 2. Scanned image-only PDF (exercises Tesseract OCR)
    scanned_path = target_dir / "Scanned_Inspection_V204.pdf"
    img = Image.new("RGB", (1200, 500), "white")
    d = ImageDraw.Draw(img)
    d.text((60, 80), "SCANNED INSPECTION REPORT", fill="black")
    d.text((60, 150), "VESSEL V-204 HYDROTEST PRESSURE: 15 BAR", fill="black")
    d.text((60, 220), "INSPECTOR: MECHANICAL QA TEAM", fill="black")
    d.text((60, 290), "STANDARD: ASME SEC VIII DIV 1", fill="black")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    c2 = canvas.Canvas(str(scanned_path), pagesize=(600, 250))
    c2.drawImage(ImageReader(buf), 0, 0, width=600, height=250)
    c2.showPage()
    c2.save()
    created.append(scanned_path)

    # 3. DOCX with intentional conflicting pressure (20 bar vs 16 bar)
    docx_path = target_dir / "HAZOP_Addendum_Rev1.docx"
    ddoc = DocxDocument()
    ddoc.add_heading("Process Review Addendum", level=1)
    ddoc.add_paragraph(
        "During the HAZOP review for PRJ-2045, vendor datasheet updates showed that centrifugal pump "
        "P-101A design pressure was revised to 20 bar under maximum shut-off conditions. "
        "Normal flow rate remains 240 m3/h."
    )
    ddoc.add_heading("Equipment Schedule Summary", level=2)
    table = ddoc.add_table(rows=3, cols=4)
    for i, h in enumerate(["Tag", "Description", "Design Pressure", "Standard"]):
        table.cell(0, i).text = h
    for r_idx, row in enumerate(
        [["P-101A", "Slurry Feed Pump", "20 bar", "API 610"], ["V-204", "Surge Receiver Vessel", "12 bar", "ASME Sec VIII"]],
        start=1,
    ):
        for c_idx, val in enumerate(row):
            table.cell(r_idx, c_idx).text = val
    ddoc.save(str(docx_path))
    created.append(docx_path)

    # 4. Excel workbook with preserved formula
    xlsx_path = target_dir / "Pump_Head_Calculation.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Pump_Head_Calc"
    ws.append(["Parameter", "Tag", "Value", "Unit", "Notes"])
    ws.append(["Flow Rate", "P-101A", 240, "m3/h", "Design basis"])
    ws.append(["Total Dynamic Head", "P-101A", 52, "m", "Calculated"])
    ws.append(["Fluid Density", "P-101A", 1180, "kg/m3", "Slurry"])
    ws.append(["Hydraulic Power", "P-101A", "=ROUND((C2/3600)*C4*9.81*C3/1000,2)", "kW", "Formula retained"])
    ws.append(["Motor Rating", "M-101", 75, "kW", "IEC frame"])
    wb.save(str(xlsx_path))
    created.append(xlsx_path)

    # 5. PowerPoint presentation
    pptx_path = target_dir / "Commissioning_Readiness_Deck.pptx"
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    slide.shapes.title.text = "PRJ-2045 Commissioning Readiness"
    body = slide.placeholders[1].text_frame
    body.text = "Heat exchanger E-301A hydrostatic test completed at 22 bar."
    p = body.add_paragraph()
    p.text = "Instrument loop checks verified for PT-101, FT-205, and LCV-203."
    slide.notes_slide.notes_text_frame.text = "Approved by lead mechanical engineer."
    prs.save(str(pptx_path))
    created.append(pptx_path)

    # 6. P&ID engineering drawing PNG
    pid_path = target_dir / "PID-001_Slurry_Transfer.png"
    pimg = Image.new("RGB", (900, 420), "white")
    pd = ImageDraw.Draw(pimg)
    pd.rectangle([30, 30, 870, 390], outline="black", width=3)
    pd.text((50, 55), "DRAWING NO: PID-001-REV3", fill="black")
    pd.text((50, 95), "TITLE: SLURRY TRANSFER SYSTEM", fill="black")
    pd.text((50, 155), "EQUIPMENT: P-101A   V-204   E-301A", fill="black")
    pd.text((50, 215), "INSTRUMENTS: PT-101   FT-205   PSV-401", fill="black")
    pd.text((50, 275), "LINE: 4\"-P-101-CS150", fill="black")
    pd.text((50, 335), "STANDARD: ASME B31.3", fill="black")
    pimg.save(str(pid_path))
    created.append(pid_path)

    return created


def seed_demo_documents(db: Session, admin_user: User) -> None:
    """Populate a fresh demo instance with representative engineering files (only if DB is empty)."""
    if db.query(Document).count() > 0:
        return

    logger.info("DEMO_SEED=true and database is empty — seeding 6 sample engineering documents...")
    with tempfile.TemporaryDirectory(prefix="engdoc_seed_") as tmp:
        files = _create_sample_files(Path(tmp))
        for path in files:
            try:
                data = path.read_bytes()
                ext = path.suffix.lower()
                doc_type = classify_document_type(path.name, ext)
                storage_key = save_to_vault(data, ext, subdir="documents")
                doc = Document(
                    filename=path.name,
                    storage_key=storage_key,
                    file_ext=ext,
                    mime_type="application/octet-stream",
                    file_size_bytes=len(data),
                    sha256_hash=compute_sha256(data),
                    document_type=doc_type,
                    project_code="PRJ-2045",
                    status="queued",
                    uploaded_by=admin_user.id,
                )
                db.add(doc)
                db.flush()
                job = ProcessingJob(document_id=doc.id, status="queued", stage="queued")
                db.add(job)
                db.commit()
                process_document_job(doc.id, job.id, is_reprocess=False)
            except Exception as exc:
                logger.warning("Failed to seed demo file %s: %s", path.name, exc)
                db.rollback()
    logger.info("Demo seeding complete.")
