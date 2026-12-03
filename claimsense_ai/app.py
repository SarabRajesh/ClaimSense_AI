"""ClaimSense AI - Streamlit dashboard.

Run:  streamlit run app.py
"""
from __future__ import annotations

import json
import os
from collections import Counter
from datetime import datetime

import pandas as pd
import streamlit as st

from src.config import ROOT, get_settings
from src.evaluation import evaluate
from src.extractor import GeminiExtractor
from src.models import ClaimDocument
from src.pipeline import SUPPORTED_EXTENSIONS, ClaimSensePipeline, ProcessedRecord
from src.reporting import markdown_report, records_to_frame, records_to_json, summarize
from src.ui_theme import CSS, badge, kpi_html

SYNTH_DIR = ROOT / "data" / "synthetic"
GROUND_TRUTH = SYNTH_DIR / "ground_truth.json"

def _load_streamlit_secrets() -> None:
    """On Streamlit Community Cloud, secrets live in st.secrets instead of .env."""
    try:
        for key in ("GEMINI_API_KEY", "GEMINI_MODEL"):
            if key not in os.environ and key in st.secrets:
                os.environ[key] = str(st.secrets[key])
    except Exception:
        pass  # no secrets file configured; fall back to environment / .env


_load_streamlit_secrets()
settings = get_settings()
st.set_page_config(page_title="ClaimSense AI", page_icon="🩺", layout="wide")
st.markdown(f"<style>{CSS}</style>", unsafe_allow_html=True)

for key, default in {"records": [], "last_batch": [], "eval_report": None}.items():
    st.session_state.setdefault(key, default)

has_key = bool(settings.gemini_api_key)


def get_pipeline() -> ClaimSensePipeline:
    extractor = GeminiExtractor(settings.gemini_api_key, settings.gemini_model)
    return ClaimSensePipeline(extractor, settings.amount_tolerance, settings.duplicate_name_threshold)


def existing_documents() -> list[tuple[str, ClaimDocument]]:
    return [(r.record_id, r.document) for r in st.session_state.records if r.document is not None]


def process_batch(files: list[tuple[str, bytes]]) -> None:
    pipeline = get_pipeline()
    batch: list[ProcessedRecord] = []
    progress = st.progress(0.0, text="Starting batch...")
    for index, (name, data) in enumerate(files, start=1):
        record = pipeline.process(name, data, existing_documents())
        st.session_state.records.append(record)
        batch.append(record)
        progress.progress(index / len(files), text=f"{name} -> {record.status}")
    progress.empty()
    st.session_state.last_batch = batch


def run_evaluation() -> None:
    ground_truth = json.loads(GROUND_TRUTH.read_text(encoding="utf-8"))
    pipeline = get_pipeline()
    cases = []
    progress = st.progress(0.0, text="Evaluating synthetic set...")
    items = sorted(ground_truth.items())
    for index, (name, truth_dict) in enumerate(items, start=1):
        record = pipeline.process(name, (SYNTH_DIR / name).read_bytes(), existing=[])
        cases.append((name, record.document, ClaimDocument.model_validate(truth_dict)))
        progress.progress(index / len(items), text=f"Evaluated {name}")
    progress.empty()
    st.session_state.eval_report = evaluate(cases)


def render_record(record: ProcessedRecord) -> None:
    with st.container(border=True):
        top = st.columns([3, 1.2, 1.3, 1.2])
        top[0].markdown(f"**{record.source_file}**  \n`{record.record_id}`")
        top[1].markdown(badge(record.status), unsafe_allow_html=True)
        top[2].markdown(f"Method: **{record.text_method}**")
        top[3].markdown(f"Latency: **{record.latency_ms:,.0f} ms**")
        if record.error:
            st.error(record.error)
            return
        if record.missing:
            st.warning("Missing required fields: " + ", ".join(record.missing))
        if record.duplicates:
            st.error("Possible duplicate of: " + ", ".join(d["record_id"] for d in record.duplicates))
        if record.issues:
            st.dataframe(pd.DataFrame(record.issues), hide_index=True, use_container_width=True)
        with st.expander("Structured JSON"):
            st.json(record.to_dict()["extracted"])


# ---------- Header ----------
pill = "● Gemini connected" if has_key else "○ GEMINI_API_KEY missing"
st.markdown(
    f"""<div class="hero"><div>
      <div class="eyebrow">Ensemble Global · AI Innovation</div>
      <h1>ClaimSense AI</h1>
      <p>LLM-powered extraction, validation and analytics for medical claim documents</p>
    </div><div class="hero-pill">{pill}</div></div>""",
    unsafe_allow_html=True,
)

# ---------- Sidebar ----------
with st.sidebar:
    st.markdown("### Configuration")
    st.write(f"Model: `{settings.gemini_model}`")
    st.write(f"Amount tolerance: `{settings.amount_tolerance}`")
    st.write(f"Duplicate name threshold: `{settings.duplicate_name_threshold}`")
    st.caption("Edit `.env` and restart the app to change these values.")
    st.divider()
    st.write(f"Records in session: **{len(st.session_state.records)}**")
    if st.button("Clear session", use_container_width=True):
        st.session_state.records = []
        st.session_state.last_batch = []
        st.session_state.eval_report = None
        st.rerun()

tab_process, tab_records, tab_analytics, tab_eval, tab_reports = st.tabs(
    ["Process", "Records", "Analytics", "Evaluation", "Reports"]
)

# ---------- Process ----------
with tab_process:
    left, right = st.columns([3, 2])
    with left:
        st.subheader("Upload medical documents")
        uploads = st.file_uploader(
            "PDF, scanned image or text claim documents",
            type=SUPPORTED_EXTENSIONS,
            accept_multiple_files=True,
        )
        if st.button("Process uploaded documents", type="primary",
                     disabled=not (has_key and uploads), use_container_width=True):
            process_batch([(f.name, f.getvalue()) for f in uploads])
    with right:
        st.subheader("Synthetic demo set")
        st.caption("13 fictional documents, including planted missing fields, a total mismatch "
                   "and a resubmitted duplicate.")
        demo_ready = GROUND_TRUTH.exists()
        if st.button("Process demo set", disabled=not (has_key and demo_ready), use_container_width=True):
            demo_files = [(p.name, p.read_bytes()) for p in sorted(SYNTH_DIR.glob("*.pdf"))]
            process_batch(demo_files)
        if not demo_ready:
            st.info("Run `python scripts/generate_synthetic_data.py` to create the demo set.")

    if not has_key:
        st.warning("Set GEMINI_API_KEY in your .env file to enable extraction.")

    if st.session_state.last_batch:
        st.subheader("Latest batch")
        for record in st.session_state.last_batch:
            render_record(record)

# ---------- Records ----------
with tab_records:
    records = st.session_state.records
    if not records:
        st.info("No records yet. Process documents from the Process tab.")
    else:
        df = records_to_frame(records)
        statuses = st.multiselect("Filter by status", ["PASS", "NEEDS_REVIEW", "FAIL", "ERROR"],
                                  default=["PASS", "NEEDS_REVIEW", "FAIL", "ERROR"])
        filtered = df[df["status"].isin(statuses)]
        st.dataframe(filtered, hide_index=True, use_container_width=True)
        st.subheader("Record detail")
        choice = st.selectbox("Select a record", [r.record_id for r in records])
        render_record(next(r for r in records if r.record_id == choice))

# ---------- Analytics ----------
with tab_analytics:
    records = st.session_state.records
    df = records_to_frame(records)
    s = summarize(df)
    cols = st.columns(4)
    cols[0].markdown(kpi_html("Documents", f"{s['total']}"), unsafe_allow_html=True)
    cols[1].markdown(kpi_html("Pass rate", f"{s['pass_rate']:.0%}"), unsafe_allow_html=True)
    cols[2].markdown(kpi_html("Missing-field rate", f"{s['missing_rate']:.0%}"), unsafe_allow_html=True)
    cols[3].markdown(kpi_html("Avg latency", f"{s['avg_latency_ms']:,.0f} ms"), unsafe_allow_html=True)

    if records:
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**Status distribution**")
            st.bar_chart(df["status"].value_counts())
        with c2:
            st.markdown("**Document types**")
            st.bar_chart(df["document_type"].fillna("error").value_counts())

        c3, c4 = st.columns(2)
        missing_counts = Counter(f for r in records for f in r.missing)
        issue_counts = Counter(i["code"] for r in records for i in r.issues)
        with c3:
            st.markdown("**Most frequently missing fields**")
            if missing_counts:
                st.bar_chart(pd.Series(missing_counts).sort_values(ascending=False))
            else:
                st.success("No missing required fields in this session.")
        with c4:
            st.markdown("**Business-rule findings**")
            if issue_counts:
                st.bar_chart(pd.Series(issue_counts).sort_values(ascending=False))
            else:
                st.success("No business-rule violations in this session.")
    else:
        st.info("Analytics appear once documents have been processed.")

# ---------- Evaluation ----------
with tab_eval:
    st.markdown(
        "Measures extraction quality against the **ground-truth JSON** that ships with the synthetic "
        "documents. Every metric is computed from real model output, not from hard-coded values."
    )
    can_run = has_key and GROUND_TRUTH.exists()
    if st.button("Run evaluation on synthetic set", type="primary", disabled=not can_run):
        run_evaluation()

    report = st.session_state.eval_report
    if report is None:
        st.info("Run the evaluation to compute accuracy, F1 and missing-field detection metrics.")
    else:
        ov = report.overall
        m = st.columns(4)
        m[0].markdown(kpi_html("Field accuracy", f"{ov['field_accuracy']:.1%}"), unsafe_allow_html=True)
        m[1].markdown(kpi_html("Document-type accuracy", f"{ov['doc_type_accuracy']:.1%}"), unsafe_allow_html=True)
        m[2].markdown(kpi_html("Code F1", f"{ov['code_f1']:.2f}"), unsafe_allow_html=True)
        m[3].markdown(kpi_html("Missing-field F1", f"{ov['missing_f1']:.2f}"), unsafe_allow_html=True)
        st.caption(
            f"Code precision {ov['code_precision']:.2f} / recall {ov['code_recall']:.2f} · "
            f"Missing precision {ov['missing_precision']:.2f} / recall {ov['missing_recall']:.2f} · "
            f"{ov['documents']} documents, {ov['extraction_failures']} extraction failures"
        )
        st.markdown("**Per-field accuracy**")
        st.bar_chart(report.per_field.set_index("field")["accuracy"])
        st.dataframe(report.per_field, hide_index=True, use_container_width=True)
        st.markdown("**Per-document results**")
        st.dataframe(report.per_doc, hide_index=True, use_container_width=True)

# ---------- Reports ----------
with tab_reports:
    records = st.session_state.records
    if not records:
        st.info("Process documents to generate reports.")
    else:
        md = markdown_report(records, datetime.now())
        st.markdown(md)
        d1, d2, d3 = st.columns(3)
        d1.download_button("Download records (CSV)", records_to_frame(records).to_csv(index=False).encode("utf-8"),
                           "claimsense_records.csv", "text/csv", use_container_width=True)
        d2.download_button("Download structured JSON", records_to_json(records),
                           "claimsense_records.json", "application/json", use_container_width=True)
        d3.download_button("Download report (Markdown)", md.encode("utf-8"),
                           "claimsense_report.md", "text/markdown", use_container_width=True)
    if st.session_state.eval_report is not None:
        rep = st.session_state.eval_report
        st.download_button("Download evaluation per document (CSV)",
                           rep.per_doc.to_csv(index=False).encode("utf-8"),
                           "claimsense_evaluation.csv", "text/csv")
