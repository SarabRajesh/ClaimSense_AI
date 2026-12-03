"""Integration test of ingest -> extract -> validate -> duplicate detection.

The extractor here is a test double that returns the synthetic ground truth,
so the test checks the pipeline logic without network access or an API key.
"""
import json
from pathlib import Path

from src.models import ClaimDocument
from src.pipeline import ClaimSensePipeline

SYNTH = Path(__file__).resolve().parent.parent / "data" / "synthetic"


class GroundTruthExtractor:
    def __init__(self, truth_by_file):
        self.truth_by_file = truth_by_file
        self.current = None

    def extract(self, text=None, file_bytes=None, mime_type=None):
        return ClaimDocument.model_validate(self.current)


def run_demo():
    truth = json.loads((SYNTH / "ground_truth.json").read_text())
    extractor = GroundTruthExtractor(truth)
    pipeline = ClaimSensePipeline(extractor)
    records, existing = [], []
    for name in sorted(truth):
        extractor.current = truth[name]
        record = pipeline.process(name, (SYNTH / name).read_bytes(), existing)
        records.append(record)
        if record.document:
            existing.append((record.record_id, record.document))
    return {r.source_file: r for r in records}


def test_pipeline_flags_planted_problems():
    by_file = run_demo()
    assert by_file["claim_form_02.pdf"].missing == ["member_id"]
    assert "diagnosis_codes" in by_file["claim_form_03.pdf"].missing
    assert "patient_dob" in by_file["discharge_summary_05.pdf"].missing
    assert any(i["code"] == "TOTAL_MISMATCH" for i in by_file["invoice_09.pdf"].issues)
    assert by_file["invoice_09.pdf"].status == "FAIL"


def test_pipeline_detects_resubmitted_duplicate():
    by_file = run_demo()
    duplicate = by_file["claim_form_00_resubmitted.pdf"]
    assert duplicate.duplicates, "resubmitted claim should match the original"
    assert duplicate.status == "FAIL"
    assert by_file["claim_form_00.pdf"].status in {"PASS", "NEEDS_REVIEW"}


def test_clean_documents_have_no_duplicates():
    by_file = run_demo()
    assert by_file["lab_report_06.pdf"].duplicates == []
