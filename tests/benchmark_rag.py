from __future__ import annotations

import os
import statistics
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT))

_tmp = Path(tempfile.mkdtemp(prefix="engdoc_bench_"))
os.environ["DATABASE_URL"] = f"sqlite:///{(_tmp / 'bench.db').as_posix()}"
os.environ["STORAGE_DIR"] = str(_tmp / "vault")
os.environ["LLM_PROVIDER"] = "local"
os.environ["EMBEDDING_PROVIDER"] = "local"

from app.core.database import SessionLocal, init_db  # noqa: E402
from app.models.models import Document, ProcessingJob  # noqa: E402
from app.services.ingestion.pipeline import process_document_job  # noqa: E402
from app.services.rag.engine import answer_question  # noqa: E402
from app.services.rag.reranker import rerank_chunks  # noqa: E402
from app.services.rag.retriever import hybrid_retrieve  # noqa: E402
from app.services.storage import classify_document_type, compute_sha256, save_to_vault  # noqa: E402
from tests.generate_sample_docs import generate_all  # noqa: E402


BENCHMARK_QA = [
    {
        "q": "What is the normal flow rate for pump P-101A?",
        "expected_doc": "SPEC-101_Pump_Station_Design.pdf",
        "expected_page": 1,
        "supported": True,
    },
    {
        "q": "At what pressure is safety relief valve PSV-401 set to lift?",
        "expected_doc": "SPEC-101_Pump_Station_Design.pdf",
        "expected_page": 2,
        "supported": True,
    },
    {
        "q": "What is the surge receiver vessel V-204 design pressure?",
        "expected_doc": "HAZOP_Addendum_Rev1.docx",
        "expected_page": None,
        "supported": True,
    },
    {
        "q": "What is the hydraulic power formula for P-101A?",
        "expected_doc": "Pump_Head_Calculation.xlsx",
        "expected_page": 1,
        "supported": True,
    },
    {
        "q": "At what pressure was heat exchanger E-301A hydrotested?",
        "expected_doc": "Commissioning_Readiness_Deck.pptx",
        "expected_page": 1,
        "supported": True,
    },
    {
        "q": "Which line number appears on PID-001?",
        "expected_doc": "PID-001_Slurry_Transfer.png",
        "expected_page": 1,
        "supported": True,
    },
    {
        "q": "What is the hydrotest pressure for vessel V-204 in the scanned inspection report?",
        "expected_doc": "Scanned_Inspection_V204.pdf",
        "expected_page": 1,
        "supported": True,
    },
    {
        "q": "What is the turbine blade alloy composition for generator GT-999?",
        "expected_doc": None,
        "expected_page": None,
        "supported": False,
    },
    {
        "q": "What is the nuclear reactor coolant boron concentration in building Z-999?",
        "expected_doc": None,
        "expected_page": None,
        "supported": False,
    },
]


def run_benchmark() -> None:
    init_db()
    sample_dir = _tmp / "samples"
    files = generate_all(sample_dir)

    db = SessionLocal()
    ingest_times_ms: list[float] = []
    success = 0
    total = len(files)

    for _key, path in files.items():
        data = path.read_bytes()
        ext = path.suffix.lower()
        doc_type = classify_document_type(path.name, ext)
        skey = save_to_vault(data, ext, subdir="documents")
        doc = Document(
            filename=path.name,
            storage_key=skey,
            file_ext=ext,
            mime_type="application/octet-stream",
            file_size_bytes=len(data),
            sha256_hash=compute_sha256(data),
            document_type=doc_type,
            status="queued",
        )
        db.add(doc)
        db.flush()
        job = ProcessingJob(document_id=doc.id, status="queued", stage="queued")
        db.add(job)
        db.commit()

        t0 = time.perf_counter()
        process_document_job(doc.id, job.id, is_reprocess=False)
        elapsed = (time.perf_counter() - t0) * 1000
        ingest_times_ms.append(elapsed)
        db.refresh(doc)
        if doc.status == "indexed":
            success += 1

    recall_hits = 0
    citation_hits = 0
    supported_total = 0
    unsupported_correct = 0
    unsupported_total = 0
    latencies_ms: list[int] = []

    for item in BENCHMARK_QA:
        t0 = time.perf_counter()
        candidates, q_tags = hybrid_retrieve(db, item["q"], top_k=5, mode="hybrid")
        ranked = rerank_chunks(item["q"], candidates, q_tags, top_k=5)
        ans = answer_question(db, item["q"], top_k=5)
        latencies_ms.append(int((time.perf_counter() - t0) * 1000))

        if item["supported"]:
            supported_total += 1
            top_files = [c.filename for c in ranked[:3]]
            if item["expected_doc"] in top_files:
                recall_hits += 1
            cited = [
                c
                for c in ans.citations
                if c.filename == item["expected_doc"]
                and (item["expected_page"] is None or c.page_number == item["expected_page"])
                and c.verified
            ]
            if cited:
                citation_hits += 1
        else:
            unsupported_total += 1
            if ans.evidence_status == "Not found / insufficient evidence":
                unsupported_correct += 1

    db.close()

    print("=== EngDoc IQ RAG Benchmark Results ===")
    print(f"Processing Success Rate : {success}/{total} ({success/total*100:.1f}%)")
    print(f"Avg Ingestion Time      : {statistics.mean(ingest_times_ms):.1f} ms/doc")
    print(f"Retrieval Recall@3      : {recall_hits}/{supported_total} ({recall_hits/supported_total*100:.1f}%)")
    print(f"Verified Citation Acc.  : {citation_hits}/{supported_total} ({citation_hits/supported_total*100:.1f}%)")
    print(f"Unsupported Rejection   : {unsupported_correct}/{unsupported_total} ({unsupported_correct/unsupported_total*100:.1f}%)")
    print(f"Mean Query Latency      : {statistics.mean(latencies_ms):.1f} ms")


if __name__ == "__main__":
    run_benchmark()
