"""Analytics tables, summary statistics and downloadable reports."""
from __future__ import annotations

import json
from datetime import datetime

import pandas as pd

from .pipeline import ProcessedRecord

COLUMNS = [
    "record_id", "source_file", "status", "document_type", "patient_name", "claim_number",
    "date_of_service", "total_amount", "n_missing", "n_issues", "n_duplicates",
    "text_method", "latency_ms", "error",
]


def records_to_frame(records: list[ProcessedRecord]) -> pd.DataFrame:
    if not records:
        return pd.DataFrame(columns=COLUMNS)
    return pd.DataFrame([r.to_row() for r in records], columns=COLUMNS)


def summarize(df: pd.DataFrame) -> dict:
    total = len(df)
    counts = df["status"].value_counts().to_dict() if total else {}
    count = lambda status: int(counts.get(status, 0))
    return {
        "total": total,
        "pass": count("PASS"),
        "needs_review": count("NEEDS_REVIEW"),
        "fail": count("FAIL"),
        "error": count("ERROR"),
        "pass_rate": count("PASS") / total if total else 0.0,
        "avg_latency_ms": float(df["latency_ms"].mean()) if total else 0.0,
        "duplicates": int((df["n_duplicates"] > 0).sum()) if total else 0,
        "missing_rate": float((df["n_missing"] > 0).mean()) if total else 0.0,
    }


def records_to_json(records: list[ProcessedRecord]) -> bytes:
    return json.dumps([r.to_dict() for r in records], indent=2, default=str).encode("utf-8")


def markdown_report(records: list[ProcessedRecord], generated_at: datetime) -> str:
    s = summarize(records_to_frame(records))
    lines = [
        "# ClaimSense AI - Batch Processing Report",
        f"Generated: {generated_at:%Y-%m-%d %H:%M}",
        "",
        "## Summary",
        "",
        "| Metric | Value |",
        "|---|---|",
        f"| Documents processed | {s['total']} |",
        f"| PASS | {s['pass']} |",
        f"| NEEDS_REVIEW | {s['needs_review']} |",
        f"| FAIL | {s['fail']} |",
        f"| ERROR | {s['error']} |",
        f"| Pass rate | {s['pass_rate']:.1%} |",
        f"| Records with missing fields | {s['missing_rate']:.1%} |",
        f"| Records with duplicates | {s['duplicates']} |",
        f"| Mean latency | {s['avg_latency_ms']:.0f} ms |",
        "",
        "## Records",
        "",
        "| Source | Status | Type | Claim number | Missing | Issues | Duplicates |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in records:
        doc = r.document
        lines.append(
            f"| {r.source_file} | {r.status} | {doc.document_type.value if doc else '-'} | "
            f"{(doc.claim_number or '-') if doc else '-'} | {len(r.missing)} | {len(r.issues)} | {len(r.duplicates)} |"
        )

    exceptions = [r for r in records if r.status != "PASS"]
    if exceptions:
        lines += ["", "## Exceptions", ""]
        for r in exceptions:
            lines.append(f"### {r.source_file} ({r.status})")
            if r.error:
                lines.append(f"Error: {r.error}")
            if r.missing:
                lines.append(f"Missing fields: {', '.join(r.missing)}")
            for issue in r.issues:
                lines.append(f"{issue['severity'].upper()} {issue['code']}: {issue['message']}")
            for dup in r.duplicates:
                lines.append(f"Duplicate of {dup['record_id']} ({dup['reason']})")
            lines.append("")
    return "\n".join(lines)
