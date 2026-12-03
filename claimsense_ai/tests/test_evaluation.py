from datetime import date

from src.evaluation import evaluate
from src.models import ClaimDocument, DocumentType, LineItem


def truth_doc(**overrides) -> ClaimDocument:
    base = dict(
        document_type=DocumentType.CLAIM_FORM,
        patient_name="Daniel Okafor",
        patient_dob=date(1990, 11, 2),
        member_id="MBR7654321",
        provider_name="Summit General Hospital",
        claim_number="CLM-222222",
        date_of_service=date(2025, 5, 9),
        diagnosis_codes=["E11.9"],
        procedure_codes=["80053"],
        line_items=[LineItem(description="CMP", code="80053", amount=62.5)],
        total_amount=62.5,
    )
    base.update(overrides)
    return ClaimDocument(**base)


def test_perfect_extraction_scores_one():
    truth = truth_doc()
    report = evaluate([("a", truth_doc(), truth)])
    assert report.overall["field_accuracy"] == 1.0
    assert report.overall["doc_type_accuracy"] == 1.0
    assert report.overall["code_f1"] == 1.0
    assert report.overall["missing_f1"] == 1.0


def test_wrong_amount_lowers_accuracy():
    truth = truth_doc()
    report = evaluate([("a", truth_doc(total_amount=99.0), truth)])
    assert report.overall["field_accuracy"] < 1.0
    row = report.per_field.set_index("field").loc["total_amount"]
    assert row["accuracy"] == 0.0


def test_name_variation_within_fuzzy_threshold_counts_as_correct():
    truth = truth_doc()
    report = evaluate([("a", truth_doc(patient_name="Daniel Okafora"), truth)])
    assert report.per_field.set_index("field").loc["patient_name", "accuracy"] == 1.0


def test_missing_field_detection_precision_recall():
    truth = truth_doc()
    # Model wrongly reports member_id as absent (false positive) and misses nothing else.
    predicted = truth_doc(member_id=None)
    report = evaluate([("a", predicted, truth)])
    assert report.overall["missing_precision"] < 1.0
    assert report.overall["missing_recall"] == 1.0


def test_extraction_failure_is_counted_and_penalised():
    truth = truth_doc()
    report = evaluate([("a", None, truth), ("b", truth_doc(), truth)])
    assert report.overall["extraction_failures"] == 1
    assert report.overall["field_accuracy"] < 1.0
