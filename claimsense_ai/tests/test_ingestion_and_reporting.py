from datetime import datetime

import pymupdf
import pytest

from src.extractor import ExtractionError, GeminiExtractor
from src.ingestion import extract_text
from src.models import ClaimDocument, DocumentType
from src.pipeline import ProcessedRecord
from src.reporting import markdown_report, records_to_frame, summarize


def make_pdf_bytes(lines: list[str]) -> bytes:
    pdf = pymupdf.open()
    page = pdf.new_page()
    for i, line in enumerate(lines):
        page.insert_text((50, 60 + i * 18), line, fontsize=11)
    data = pdf.tobytes()
    pdf.close()
    return data


def test_native_pdf_text_extracted_without_ocr():
    data = make_pdf_bytes(["HEALTH INSURANCE CLAIM FORM", "Patient Name: Robert Kim", "Member ID: MBR1234567"])
    text, method = extract_text("claim.pdf", data)
    assert method == "pymupdf"
    assert "Patient Name: Robert Kim" in text


def test_unsupported_extension_rejected():
    with pytest.raises(ValueError):
        extract_text("archive.zip", b"PK")


def test_extractor_requires_api_key():
    with pytest.raises(ExtractionError):
        GeminiExtractor(api_key="")


def test_records_frame_and_summary():
    ok = ProcessedRecord("r1", "a.pdf", "pymupdf", 120.0, ClaimDocument(document_type=DocumentType.INVOICE),
                         status="PASS")
    bad = ProcessedRecord("r2", "b.pdf", "ocr", 300.0, None, error="boom", status="ERROR")
    df = records_to_frame([ok, bad])
    summary = summarize(df)
    assert summary["total"] == 2
    assert summary["pass"] == 1 and summary["error"] == 1
    assert summary["pass_rate"] == 0.5
    assert "| b.pdf | ERROR |" in markdown_report([ok, bad], datetime(2026, 12, 3))


def test_empty_frame_has_columns():
    df = records_to_frame([])
    assert {"status", "latency_ms", "n_duplicates"} <= set(df.columns)
    assert summarize(df)["total"] == 0
