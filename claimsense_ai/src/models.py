"""Pydantic schemas describing a structured medical-claim document."""
from __future__ import annotations

from datetime import date
from enum import Enum

from pydantic import BaseModel, Field, field_validator


class DocumentType(str, Enum):
    CLAIM_FORM = "claim_form"
    DISCHARGE_SUMMARY = "discharge_summary"
    LAB_REPORT = "lab_report"
    INVOICE = "invoice"
    UNKNOWN = "unknown"


def _blank_to_none(value):
    if isinstance(value, str):
        value = value.strip()
        return value or None
    return value


class LineItem(BaseModel):
    description: str
    code: str | None = None
    amount: float = Field(ge=0)

    @field_validator("description", "code", mode="before")
    @classmethod
    def _clean_text(cls, value):
        return _blank_to_none(value)


class ClaimDocument(BaseModel):
    """Canonical structured representation of one medical document."""

    document_type: DocumentType = DocumentType.UNKNOWN
    patient_name: str | None = None
    patient_dob: date | None = None
    member_id: str | None = None
    provider_name: str | None = None
    claim_number: str | None = None
    date_of_service: date | None = None
    diagnosis_codes: list[str] = Field(default_factory=list)
    procedure_codes: list[str] = Field(default_factory=list)
    line_items: list[LineItem] = Field(default_factory=list)
    total_amount: float | None = None
    currency: str = "USD"

    @field_validator("patient_name", "provider_name", "member_id", "claim_number", "currency", mode="before")
    @classmethod
    def _clean_scalar(cls, value):
        return _blank_to_none(value)

    @field_validator("diagnosis_codes", "procedure_codes", mode="before")
    @classmethod
    def _normalize_codes(cls, value):
        if not value:
            return []
        cleaned = (str(code).strip().upper().replace(" ", "") for code in value)
        return [code for code in cleaned if code]
