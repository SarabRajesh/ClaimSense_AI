"""Missing-field detection, business-rule validation and duplicate detection."""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from datetime import date
from difflib import SequenceMatcher

from .models import ClaimDocument, DocumentType

REQUIRED_FIELDS: dict[DocumentType, list[str]] = {
    DocumentType.CLAIM_FORM: [
        "patient_name", "patient_dob", "member_id", "provider_name",
        "claim_number", "date_of_service", "diagnosis_codes", "total_amount",
    ],
    DocumentType.DISCHARGE_SUMMARY: [
        "patient_name", "patient_dob", "provider_name", "date_of_service", "diagnosis_codes",
    ],
    DocumentType.LAB_REPORT: ["patient_name", "patient_dob", "provider_name", "date_of_service"],
    DocumentType.INVOICE: ["patient_name", "provider_name", "claim_number", "total_amount", "line_items"],
    DocumentType.UNKNOWN: ["patient_name"],
}

ICD10_PATTERN = re.compile(r"^[A-TV-Z][0-9][0-9A-Z](\.[0-9A-Z]{1,4})?$")
MEMBER_ID_PATTERN = re.compile(r"^[A-Z]{3}\d{7}$")
CLAIM_NUMBER_PATTERN = re.compile(r"^CLM-\d{6}$")
HIGH_VALUE_THRESHOLD = 100_000.0


@dataclass
class Issue:
    code: str
    severity: str  # "error" or "warning"
    field: str
    message: str

    def to_dict(self) -> dict:
        return asdict(self)


def missing_fields(doc: ClaimDocument, doc_type: DocumentType | None = None) -> list[str]:
    """Return required fields that are empty for the (given or detected) document type."""
    required = REQUIRED_FIELDS.get(doc_type or doc.document_type, REQUIRED_FIELDS[DocumentType.UNKNOWN])
    missing = []
    for name in required:
        value = getattr(doc, name)
        if value is None or value == "" or value == []:
            missing.append(name)
    return missing


def validate_business_rules(
    doc: ClaimDocument,
    amount_tolerance: float = 0.01,
    today: date | None = None,
) -> list[Issue]:
    today = today or date.today()
    issues: list[Issue] = []

    if doc.document_type == DocumentType.UNKNOWN:
        issues.append(Issue("UNKNOWN_TYPE", "warning", "document_type", "Document type could not be classified."))

    if doc.date_of_service and doc.date_of_service > today:
        issues.append(Issue("FUTURE_SERVICE_DATE", "error", "date_of_service", "Date of service is in the future."))

    if doc.patient_dob:
        if doc.patient_dob > today:
            issues.append(Issue("FUTURE_DOB", "error", "patient_dob", "Date of birth is in the future."))
        elif (today - doc.patient_dob).days / 365.25 > 120:
            issues.append(Issue("IMPLAUSIBLE_AGE", "warning", "patient_dob", "Patient age exceeds 120 years."))
        if doc.date_of_service and doc.patient_dob >= doc.date_of_service:
            issues.append(Issue("DOB_AFTER_SERVICE", "error", "patient_dob",
                                "Date of birth must precede the date of service."))

    if doc.member_id and not MEMBER_ID_PATTERN.match(doc.member_id):
        issues.append(Issue("MALFORMED_MEMBER_ID", "warning", "member_id",
                            "Member ID does not match the expected format AAA1234567."))

    if doc.claim_number and not CLAIM_NUMBER_PATTERN.match(doc.claim_number):
        issues.append(Issue("MALFORMED_CLAIM_NUMBER", "warning", "claim_number",
                            "Claim number does not match the expected format CLM-123456."))

    for code in doc.diagnosis_codes:
        if not ICD10_PATTERN.match(code):
            issues.append(Issue("INVALID_ICD10", "error", "diagnosis_codes",
                                f"'{code}' is not a valid ICD-10-CM code."))

    if doc.total_amount is not None:
        if doc.total_amount <= 0:
            issues.append(Issue("NON_POSITIVE_AMOUNT", "error", "total_amount",
                                "Total amount must be greater than zero."))
        if doc.line_items:
            line_sum = round(sum(item.amount for item in doc.line_items), 2)
            if abs(line_sum - doc.total_amount) > amount_tolerance:
                issues.append(Issue("TOTAL_MISMATCH", "error", "total_amount",
                                    f"Line items sum to {line_sum:.2f} but total is {doc.total_amount:.2f}."))
        if doc.total_amount > HIGH_VALUE_THRESHOLD:
            issues.append(Issue("HIGH_VALUE_CLAIM", "warning", "total_amount",
                                "High-value claim flagged for manual review."))

    return issues


def _similarity(a: str, b: str) -> float:
    norm = lambda s: re.sub(r"\s+", " ", s.lower()).strip()
    return SequenceMatcher(None, norm(a), norm(b)).ratio()


def find_duplicates(
    doc: ClaimDocument,
    existing: list[tuple[str, ClaimDocument]],
    name_threshold: float = 0.9,
) -> list[dict]:
    """Detect exact claim-number matches and fuzzy same-patient/same-service matches."""
    matches: list[dict] = []
    for record_id, other in existing:
        if doc.claim_number and doc.claim_number == other.claim_number:
            matches.append({"record_id": record_id, "reason": "Same claim number", "score": 1.0})
            continue
        if (
            doc.patient_name and other.patient_name
            and doc.patient_dob and doc.patient_dob == other.patient_dob
            and doc.date_of_service and doc.date_of_service == other.date_of_service
            and doc.total_amount is not None and other.total_amount is not None
            and abs(doc.total_amount - other.total_amount) < 0.01
        ):
            score = _similarity(doc.patient_name, other.patient_name)
            if score >= name_threshold:
                matches.append({
                    "record_id": record_id,
                    "reason": "Same patient, service date and amount",
                    "score": round(score, 3),
                })
    return matches


def determine_status(issues: list[dict], missing: list[str], duplicates: list[dict]) -> str:
    if duplicates or any(issue["severity"] == "error" for issue in issues):
        return "FAIL"
    if missing or issues:
        return "NEEDS_REVIEW"
    return "PASS"


def validate_record(
    doc: ClaimDocument,
    existing: list[tuple[str, ClaimDocument]],
    amount_tolerance: float = 0.01,
    name_threshold: float = 0.9,
    today: date | None = None,
) -> dict:
    missing = missing_fields(doc)
    issues = [issue.to_dict() for issue in validate_business_rules(doc, amount_tolerance, today)]
    duplicates = find_duplicates(doc, existing, name_threshold)
    return {
        "missing": missing,
        "issues": issues,
        "duplicates": duplicates,
        "status": determine_status(issues, missing, duplicates),
    }
