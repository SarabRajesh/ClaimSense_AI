"""Generate realistic synthetic medical-claim PDFs and their exact ground truth.

Run from the project root:  python scripts/generate_synthetic_data.py
Output: data/synthetic/*.pdf and data/synthetic/ground_truth.json
All patients, providers and identifiers are fictional.
"""
from __future__ import annotations

import json
import random
from datetime import date, timedelta
from pathlib import Path

import pymupdf

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "data" / "synthetic"

PATIENTS = [
    ("Maria Gonzalez", "1979-06-21"), ("Daniel Okafor", "1990-11-02"),
    ("Priya Raman", "1985-02-14"), ("James Whitfield", "1958-09-30"),
    ("Aisha Rahman", "1993-04-09"), ("Robert Kim", "1971-12-18"),
    ("Elena Petrova", "1988-07-27"), ("Michael OBrien", "1964-01-05"),
]
PROVIDERS = [
    "Riverside Medical Center", "Lakeshore Diagnostics Lab",
    "Summit General Hospital", "Cedar Valley Family Clinic",
]
DIAGNOSES = [
    ("I10", "Essential hypertension"),
    ("E11.9", "Type 2 diabetes mellitus without complications"),
    ("J18.9", "Pneumonia, unspecified organism"),
    ("M54.50", "Low back pain, unspecified"),
    ("K35.80", "Unspecified acute appendicitis"),
    ("I50.9", "Heart failure, unspecified"),
    ("J45.909", "Unspecified asthma, uncomplicated"),
]
PROCEDURES = [
    ("99213", "Office visit, established patient", 145.00),
    ("80053", "Comprehensive metabolic panel", 62.50),
    ("71046", "Chest X-ray, two views", 118.75),
    ("93000", "Electrocardiogram, complete", 89.00),
    ("99285", "Emergency department visit, high complexity", 612.40),
    ("36415", "Venipuncture", 14.25),
]
TITLES = {
    "claim_form": "HEALTH INSURANCE CLAIM FORM",
    "discharge_summary": "HOSPITAL DISCHARGE SUMMARY",
    "lab_report": "LABORATORY REPORT",
    "invoice": "MEDICAL SERVICES INVOICE",
}

# Each entry: (document type, options). Options control realism and planted errors.
PLAN = [
    ("claim_form", {}),
    ("claim_form", {"date_style": "long"}),
    ("claim_form", {"omit": ["member_id"]}),
    ("claim_form", {"omit": ["diagnosis_codes"]}),
    ("discharge_summary", {}),
    ("discharge_summary", {"omit": ["patient_dob"], "date_style": "long"}),
    ("lab_report", {}),
    ("lab_report", {"omit": ["provider_name"]}),
    ("invoice", {}),
    ("invoice", {"total_offset": 35.0}),  # printed total differs from line items
    ("claim_form", {"omit": ["claim_number"], "date_style": "long"}),
    ("invoice", {"omit": ["claim_number"], "date_style": "long"}),
]


def build_truth(rng: random.Random, doc_type: str, omit: list[str], total_offset: float) -> dict:
    name, dob = rng.choice(PATIENTS)
    dos = date(2025, 1, 1) + timedelta(days=rng.randint(0, 600))
    diagnoses = rng.sample(DIAGNOSES, rng.randint(1, 2)) if doc_type in ("claim_form", "discharge_summary") else []
    procedures = rng.sample(PROCEDURES, rng.randint(1, 3))
    items = [{"description": desc, "code": code, "amount": amount} for code, desc, amount in procedures]
    total = round(sum(item["amount"] for item in items) + total_offset, 2)
    truth = {
        "document_type": doc_type,
        "patient_name": name,
        "patient_dob": dob,
        "member_id": f"MBR{rng.randint(1000000, 9999999)}",
        "provider_name": rng.choice(PROVIDERS),
        "claim_number": f"CLM-{rng.randint(100000, 999999)}",
        "date_of_service": dos.isoformat(),
        "diagnosis_codes": [code for code, _ in diagnoses],
        "procedure_codes": [code for code, _, _ in procedures],
        "line_items": items,
        "total_amount": total,
        "currency": "USD",
    }
    for key in omit:  # planted missing fields -> ground truth is empty too
        truth[key] = [] if isinstance(truth[key], list) else None
    return truth


def render_lines(doc_type: str, truth: dict, date_style: str = "short") -> list[str]:
    def fmt(iso: str | None) -> str | None:
        if not iso:
            return None
        parsed = date.fromisoformat(iso)
        return parsed.strftime("%B %d, %Y") if date_style == "long" else parsed.strftime("%m/%d/%Y")

    rows = [
        ("Claim Number", truth["claim_number"]),
        ("Patient Name", truth["patient_name"]),
        ("Date of Birth", fmt(truth["patient_dob"])),
        ("Member ID", truth["member_id"]),
        ("Provider", truth["provider_name"]),
        ("Date of Service", fmt(truth["date_of_service"])),
        ("Diagnosis Codes (ICD-10)", ", ".join(truth["diagnosis_codes"]) or None),
        ("Procedure Codes (CPT)", ", ".join(truth["procedure_codes"]) or None),
    ]
    lines = [TITLES[doc_type], ""]
    lines += [f"{label}: {value}" for label, value in rows if value]
    if truth["line_items"]:
        lines += ["", "Description                              Code       Amount"]
        for item in truth["line_items"]:
            lines.append(f"{item['description'][:36]:<38}{item['code']:<11}${item['amount']:,.2f}")
        lines.append("")
    if truth["total_amount"] is not None:
        lines.append(f"Total Charges: ${truth['total_amount']:,.2f}")
    return lines


def write_pdf(path: Path, lines: list[str]) -> None:
    pdf = pymupdf.open()
    page = pdf.new_page(width=612, height=792)
    y = 64
    for index, line in enumerate(lines):
        if y > 740:
            page = pdf.new_page(width=612, height=792)
            y = 64
        is_title = index == 0
        page.insert_text(
            (56, y), line, fontsize=15 if is_title else 11, fontname="helv",
            color=(0.04, 0.15, 0.30) if is_title else (0, 0, 0),
        )
        y += 26 if is_title else 17
    pdf.save(path)
    pdf.close()


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rng = random.Random(20260603)
    ground_truth: dict[str, dict] = {}

    for index, (doc_type, opts) in enumerate(PLAN):
        truth = build_truth(rng, doc_type, opts.get("omit", []), opts.get("total_offset", 0.0))
        name = f"{doc_type}_{index:02d}.pdf"
        write_pdf(OUT_DIR / name, render_lines(doc_type, truth, opts.get("date_style", "short")))
        ground_truth[name] = truth

    # A resubmitted copy of claim_form_00 to exercise duplicate detection.
    duplicate_name = "claim_form_00_resubmitted.pdf"
    write_pdf(OUT_DIR / duplicate_name, render_lines("claim_form", ground_truth["claim_form_00.pdf"]))
    ground_truth[duplicate_name] = dict(ground_truth["claim_form_00.pdf"])

    (OUT_DIR / "ground_truth.json").write_text(json.dumps(ground_truth, indent=2), encoding="utf-8")
    print(f"Wrote {len(ground_truth)} synthetic documents to {OUT_DIR}")


if __name__ == "__main__":
    main()
