from src.models import ClaimDocument, DocumentType


def test_codes_are_normalised():
    doc = ClaimDocument(diagnosis_codes=[" i10 ", "e11 .9"], procedure_codes=None)
    assert doc.diagnosis_codes == ["I10", "E11.9"]
    assert doc.procedure_codes == []


def test_blank_strings_become_none():
    doc = ClaimDocument(patient_name="   ", member_id="")
    assert doc.patient_name is None
    assert doc.member_id is None


def test_default_type_is_unknown():
    assert ClaimDocument().document_type == DocumentType.UNKNOWN
