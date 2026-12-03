"""Genuine evaluation: compares extracted documents against ground truth.

Metrics
- Field accuracy: per-field exact match (amounts within 1 cent, names fuzzy >= 0.9,
  dates/IDs normalised exact match). Micro-averaged over all fields.
- Document-type accuracy.
- Code precision/recall/F1 over diagnosis + procedure codes (set overlap, micro-averaged).
- Missing-field detection precision/recall/F1 over required fields of the true type.
Extraction failures are scored as an empty prediction, so they lower every metric.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from difflib import SequenceMatcher
from enum import Enum

import pandas as pd

from .models import ClaimDocument, DocumentType
from .validation import REQUIRED_FIELDS, missing_fields

SCALAR_FIELDS = [
    "document_type", "patient_name", "patient_dob", "member_id", "provider_name",
    "claim_number", "date_of_service", "total_amount",
]
SET_FIELDS = ["diagnosis_codes", "procedure_codes"]


@dataclass
class EvaluationReport:
    overall: dict
    per_field: pd.DataFrame
    per_doc: pd.DataFrame


def _plain(value):
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, date):
        return value.isoformat()
    return value


def _is_empty(value) -> bool:
    return value is None or value == "" or value == []


def _norm(text) -> str:
    text = re.sub(r"\s+", " ", str(text).lower())
    return re.sub(r"[^a-z0-9 ]", "", text).strip()


def field_correct(name: str, predicted, truth) -> bool:
    if _is_empty(predicted) and _is_empty(truth):
        return True
    if _is_empty(predicted) or _is_empty(truth):
        return False
    predicted, truth = _plain(predicted), _plain(truth)
    if name == "total_amount":
        return abs(float(predicted) - float(truth)) <= 0.01
    if name in ("patient_name", "provider_name"):
        return SequenceMatcher(None, _norm(predicted), _norm(truth)).ratio() >= 0.9
    if name in ("patient_dob", "date_of_service", "document_type"):
        return str(predicted) == str(truth)
    return _norm(predicted) == _norm(truth)


def _prf(tp: int, fp: int, fn: int) -> tuple[float, float, float]:
    """Precision/recall/F1. An undefined ratio (nothing predicted, or nothing to find) counts as 1.0,
    so a document with no true gaps and no flagged gaps scores perfectly."""
    precision = tp / (tp + fp) if tp + fp else 1.0
    recall = tp / (tp + fn) if tp + fn else 1.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return precision, recall, f1


def evaluate(cases: list[tuple[str, ClaimDocument | None, ClaimDocument]]) -> EvaluationReport:
    """cases: list of (doc_id, predicted document or None on failure, ground-truth document)."""
    hits = {name: [0, 0] for name in SCALAR_FIELDS + SET_FIELDS}  # [correct, total]
    code_tp = code_fp = code_fn = 0
    miss_tp = miss_fp = miss_fn = 0
    type_correct = 0
    failures = 0
    rows = []

    for doc_id, predicted, truth in cases:
        failed = predicted is None
        failures += int(failed)
        predicted = predicted or ClaimDocument()

        doc_hits = 0
        for name in SCALAR_FIELDS:
            ok = field_correct(name, getattr(predicted, name), getattr(truth, name))
            hits[name][0] += int(ok)
            hits[name][1] += 1
            doc_hits += int(ok)
        for name in SET_FIELDS:
            pred_set, truth_set = set(getattr(predicted, name)), set(getattr(truth, name))
            hits[name][0] += int(pred_set == truth_set)
            hits[name][1] += 1
            doc_hits += int(pred_set == truth_set)
            code_tp += len(pred_set & truth_set)
            code_fp += len(pred_set - truth_set)
            code_fn += len(truth_set - pred_set)

        type_ok = predicted.document_type == truth.document_type
        type_correct += int(type_ok)

        required = REQUIRED_FIELDS.get(truth.document_type, REQUIRED_FIELDS[DocumentType.UNKNOWN])
        predicted_missing = set(missing_fields(predicted, doc_type=truth.document_type))
        true_missing = set(missing_fields(truth))
        for name in required:
            p, t = name in predicted_missing, name in true_missing
            miss_tp += int(p and t)
            miss_fp += int(p and not t)
            miss_fn += int(t and not p)

        total_fields = len(SCALAR_FIELDS) + len(SET_FIELDS)
        rows.append({
            "document": doc_id,
            "extraction_failed": failed,
            "type_correct": type_ok,
            "field_accuracy": round(doc_hits / total_fields, 3),
            "predicted_type": predicted.document_type.value,
            "true_type": truth.document_type.value,
        })

    total_correct = sum(c for c, _ in hits.values())
    total_count = sum(t for _, t in hits.values())
    cp, cr, cf = _prf(code_tp, code_fp, code_fn)
    mp, mr, mf = _prf(miss_tp, miss_fp, miss_fn)
    n = len(cases)

    overall = {
        "documents": n,
        "extraction_failures": failures,
        "field_accuracy": total_correct / total_count if total_count else 0.0,
        "doc_type_accuracy": type_correct / n if n else 0.0,
        "code_precision": cp, "code_recall": cr, "code_f1": cf,
        "missing_precision": mp, "missing_recall": mr, "missing_f1": mf,
    }
    per_field = pd.DataFrame(
        [{"field": k, "accuracy": (c / t if t else 0.0), "correct": c, "total": t} for k, (c, t) in hits.items()]
    )
    return EvaluationReport(overall=overall, per_field=per_field, per_doc=pd.DataFrame(rows))
