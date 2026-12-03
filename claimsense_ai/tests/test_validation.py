from datetime import date

from src.models import ClaimDocument, DocumentType, LineItem
from src.validation import find_duplicates, missing_fields, validate_business_rules, validate_record

TODAY = date(2026, 12, 3)


def good_claim(**overrides) -> ClaimDocument:
    base = dict(
        document_type=DocumentType.CLAIM_FORM,
        patient_name="Maria Gonzalez",
        patient_dob=date(1979, 6, 21),
        member_id="MBR1234567",
        provider_name="Riverside Medical Center",
        claim_number="CLM-123456",
        date_of_service=date(2026, 3, 4),
        diagnosis_codes=["I10"],
        procedure_codes=["99213"],
        line_items=[LineItem(description="Office visit", code="99213", amount=145.0)],
        total_amount=145.0,
    )
    base.update(overrides)
    return ClaimDocument(**base)


def codes(issues):
    return {i.code for i in issues}


def test_clean_document_passes_everything():
    doc = good_claim()
    assert missing_fields(doc) == []
    assert validate_business_rules(doc, today=TODAY) == []
    result = validate_record(doc, [], today=TODAY)
    assert result["status"] == "PASS"


def test_missing_required_fields_detected():
    doc = good_claim(member_id=None, diagnosis_codes=[])
    assert set(missing_fields(doc)) == {"member_id", "diagnosis_codes"}
    assert validate_record(doc, [], today=TODAY)["status"] == "NEEDS_REVIEW"


def test_total_mismatch_is_error():
    doc = good_claim(total_amount=180.0)
    assert "TOTAL_MISMATCH" in codes(validate_business_rules(doc, today=TODAY))
    assert validate_record(doc, [], today=TODAY)["status"] == "FAIL"


def test_invalid_icd10_code_flagged():
    doc = good_claim(diagnosis_codes=["ZZ99"])
    assert "INVALID_ICD10" in codes(validate_business_rules(doc, today=TODAY))


def test_future_service_date_flagged():
    doc = good_claim(date_of_service=date(2027, 1, 1))
    assert "FUTURE_SERVICE_DATE" in codes(validate_business_rules(doc, today=TODAY))


def test_dob_after_service_flagged():
    doc = good_claim(patient_dob=date(2026, 6, 1))
    assert "DOB_AFTER_SERVICE" in codes(validate_business_rules(doc, today=TODAY))


def test_malformed_member_and_claim_numbers_warn():
    doc = good_claim(member_id="123", claim_number="X-1")
    found = codes(validate_business_rules(doc, today=TODAY))
    assert {"MALFORMED_MEMBER_ID", "MALFORMED_CLAIM_NUMBER"} <= found


def test_duplicate_by_claim_number():
    doc = good_claim()
    matches = find_duplicates(doc, [("older-record", good_claim())])
    assert matches and matches[0]["reason"] == "Same claim number"
    assert validate_record(doc, [("older-record", good_claim())], today=TODAY)["status"] == "FAIL"


def test_fuzzy_duplicate_same_patient_service_and_amount():
    doc = good_claim(claim_number="CLM-999999", patient_name="Maria Gonzales")
    matches = find_duplicates(doc, [("older-record", good_claim())], name_threshold=0.9)
    assert matches and matches[0]["reason"].startswith("Same patient")


def test_no_duplicate_for_different_patient():
    doc = good_claim(claim_number="CLM-999999", patient_name="Robert Kim")
    assert find_duplicates(doc, [("older-record", good_claim())]) == []
