from __future__ import annotations

import re
from typing import Iterable

# Equipment tags: P-101, P-101A, V-204, E-301, HX-102B, TK-501, K-401, C-201, R-101, F-105
_EQUIPMENT_RE = re.compile(
    r"\b(?:P|V|E|HX|TK|T|K|C|R|F|M|B|G|AG|CV|PU|CP|HE|ST|DR|BL|FL|SC|MX)-\d{2,4}[A-Z]?\b"
)

# Instrument tags: PT-101, FT-205, TIC-301, LT-102A, PSV-401, LCV-203, PCV-102, PDT-110, FY-205
_INSTRUMENT_RE = re.compile(
    r"\b(?:PT|PI|PC|PCV|PDT|PDI|FT|FI|FC|FCV|FE|FY|TT|TI|TC|TIC|TCV|TE|LT|LI|LC|LCV|LG|LS|PSV|PRV|PV|XV|MOV|SDV|BDV|AT|AI|VT|ZI|HS|ZS|ES)-?\d{2,4}[A-Z]?\b"
)

# Pipe / line numbers: 4"-P-101-CS150, 6"-CW-204-A1A, 2-NG-1001-SS316
_LINE_RE = re.compile(
    r'\b\d{1,2}(?:/\d)?["\']?\s*-\s*[A-Z]{1,4}\s*-\s*\d{2,5}(?:\s*-\s*[A-Z0-9]{2,8})?\b'
)

# Drawing numbers: DWG-1001, PID-002-REV3, PFD-100-01, ISO-204-A
_DRAWING_RE = re.compile(
    r"\b(?:DWG|PID|P&ID|PFD|ISO|GA|SLD|SHT)[-_]\d{2,6}(?:[-_][A-Z0-9]{1,8})*\b",
    re.IGNORECASE,
)

# Engineering standards: ASME B31.3, API 650, ISO 9001, ASTM A106, IEEE 802.3, ANSI/ISA-5.1
_STANDARD_RE = re.compile(
    r"\b(?:ASME|API|ISO|ASTM|ANSI|IEEE|IEC|ISA|NFPA|EN|DIN|BS)\s+[A-Z0-9.\-/]{2,12}\b"
)

# Revision identifiers: Rev A, Rev. 3, REV-02
_REV_RE = re.compile(r"\bREV(?:ISION)?\.?\s*[-:]?\s*([A-Z0-9]{1,4})\b", re.IGNORECASE)


def extract_engineering_tags(text: str) -> list[str]:
    """Return deduplicated, sorted engineering tags, line numbers, drawing IDs, and standards."""
    if not text:
        return []
    found: set[str] = set()
    for regex in (_EQUIPMENT_RE, _INSTRUMENT_RE, _LINE_RE, _DRAWING_RE, _STANDARD_RE):
        for m in regex.findall(text):
            cleaned = re.sub(r"\s+", " ", m.strip()).upper()
            if 3 <= len(cleaned) <= 32:
                found.add(cleaned)
    return sorted(found)[:80]


def extract_drawing_number(text: str, filename: str = "") -> str | None:
    for source in (filename, text[:4000] if text else ""):
        match = _DRAWING_RE.search(source)
        if match:
            return match.group(0).upper()
    return None


def extract_revision(text: str, filename: str = "") -> str | None:
    for source in (filename, text[:2000] if text else ""):
        match = _REV_RE.search(source)
        if match:
            return f"Rev {match.group(1).upper()}"
    return None


def merge_tags(tag_lists: Iterable[Iterable[str]], limit: int = 120) -> list[str]:
    merged: set[str] = set()
    for tags in tag_lists:
        for t in tags:
            if t:
                merged.add(t.upper())
    return sorted(merged)[:limit]
