"""End-to-end pipeline: ingest -> extract (Gemini) -> validate -> record."""
from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from .extractor import GeminiExtractor
from .ingestion import MIN_TEXT_CHARS, extract_text, mime_for
from .models import ClaimDocument
from .validation import validate_record

SUPPORTED_EXTENSIONS = ["pdf", "png", "jpg", "jpeg", "tif", "tiff", "txt"]


@dataclass
class ProcessedRecord:
    record_id: str
    source_file: str
    text_method: str
    latency_ms: float
    document: ClaimDocument | None = None
    error: str | None = None
    missing: list[str] = field(default_factory=list)
    issues: list[dict] = field(default_factory=list)
    duplicates: list[dict] = field(default_factory=list)
    status: str = "PENDING"

    def to_row(self) -> dict:
        doc = self.document
        return {
            "record_id": self.record_id,
            "source_file": self.source_file,
            "status": self.status,
            "document_type": doc.document_type.value if doc else None,
            "patient_name": doc.patient_name if doc else None,
            "claim_number": doc.claim_number if doc else None,
            "date_of_service": doc.date_of_service.isoformat() if doc and doc.date_of_service else None,
            "total_amount": doc.total_amount if doc else None,
            "n_missing": len(self.missing),
            "n_issues": len(self.issues),
            "n_duplicates": len(self.duplicates),
            "text_method": self.text_method,
            "latency_ms": self.latency_ms,
            "error": self.error,
        }

    def to_dict(self) -> dict:
        return {
            "record_id": self.record_id,
            "source_file": self.source_file,
            "status": self.status,
            "text_method": self.text_method,
            "latency_ms": self.latency_ms,
            "error": self.error,
            "missing_fields": self.missing,
            "issues": self.issues,
            "duplicates": self.duplicates,
            "extracted": self.document.model_dump(mode="json") if self.document else None,
        }


class ClaimSensePipeline:
    def __init__(self, extractor: GeminiExtractor, amount_tolerance: float = 0.01, name_threshold: float = 0.9):
        self.extractor = extractor
        self.amount_tolerance = amount_tolerance
        self.name_threshold = name_threshold

    def process(
        self,
        filename: str,
        data: bytes,
        existing: list[tuple[str, ClaimDocument]] | None = None,
    ) -> ProcessedRecord:
        existing = existing or []
        record_id = f"{Path(filename).stem[:32]}-{uuid.uuid4().hex[:6]}"
        started = time.perf_counter()
        method = "unknown"

        try:
            text, method = extract_text(filename, data)
            if method == "plaintext" or len(text.strip()) >= MIN_TEXT_CHARS:
                document = self.extractor.extract(text=text)
            else:  # no usable text layer or OCR -> let Gemini read the file directly
                method = "gemini_multimodal"
                document = self.extractor.extract(file_bytes=data, mime_type=mime_for(filename))
        except Exception as exc:  # any ingestion, API or schema failure becomes a record error
            return ProcessedRecord(
                record_id=record_id,
                source_file=filename,
                text_method=method,
                latency_ms=round((time.perf_counter() - started) * 1000, 1),
                error=str(exc),
                status="ERROR",
            )

        result = validate_record(document, existing, self.amount_tolerance, self.name_threshold)
        return ProcessedRecord(
            record_id=record_id,
            source_file=filename,
            text_method=method,
            latency_ms=round((time.perf_counter() - started) * 1000, 1),
            document=document,
            missing=result["missing"],
            issues=result["issues"],
            duplicates=result["duplicates"],
            status=result["status"],
        )
