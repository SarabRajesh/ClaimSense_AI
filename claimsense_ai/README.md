# ClaimSense AI

**LLM-Powered Intelligent Healthcare Document Processing and Validation**

ClaimSense AI ingests medical claim documents (PDFs, scanned images, text), uses Google's
Gemini API to extract structured JSON, then runs deterministic validation: missing-field
detection, healthcare business rules, and duplicate detection. Results feed an analytics
dashboard, automated reports, and an evaluation module that measures extraction quality
against ground truth.

Built with Python, Gemini API, PyMuPDF, Tesseract OCR (optional), Pydantic, Pandas, and Streamlit.

---

## Features

| Area | What it does |
|---|---|
| Ingestion | Native PDF text via PyMuPDF; scanned pages rasterised at 300 DPI and OCR'd with Tesseract when available; images and `.txt` supported |
| Extraction | Gemini returns JSON constrained by a Pydantic schema (`ClaimDocument`); low-temperature, retries with backoff; falls back to sending the raw PDF/image to Gemini when no usable text exists |
| Structured output | Validated, normalised records: ICD-10 and CPT codes uppercased, blanks mapped to null, dates parsed, line items typed |
| Missing-field detection | Required-field sets per document type (claim form, discharge summary, lab report, invoice) |
| Business rules | Future service dates, DOB after service, implausible age, ICD-10 format, member-ID and claim-number format, line-item vs total reconciliation, non-positive and high-value amounts |
| Duplicate detection | Exact claim-number match, plus fuzzy match on same patient (name similarity), date of birth, service date and amount, across the session and within a batch |
| Status | `PASS`, `NEEDS_REVIEW` (missing fields or warnings), `FAIL` (errors or duplicates), `ERROR` (extraction failed) |
| Analytics | KPI cards, status and document-type distribution, most common missing fields, rule-violation frequency (Pandas) |
| Evaluation | Field accuracy, document-type accuracy, code precision/recall/F1, missing-field precision/recall/F1, per-document results against ground truth |
| Reports | Markdown batch report, CSV and JSON exports, evaluation CSV |
| Synthetic data | Generator producing 13 realistic fictional claim PDFs with exact ground-truth JSON and planted errors |

---

## Project structure

```
claimsense_ai/
├── app.py                          # Streamlit dashboard (5 tabs)
├── src/
│   ├── config.py                   # Settings from .env
│   ├── models.py                   # Pydantic schemas (ClaimDocument, LineItem, DocumentType)
│   ├── ingestion.py                # PyMuPDF text, OCR, file-type handling
│   ├── extractor.py                # Gemini client, prompt, retries, JSON parsing
│   ├── validation.py               # Required fields, business rules, duplicates, status
│   ├── pipeline.py                 # ingest -> extract -> validate orchestration
│   ├── evaluation.py               # Ground-truth metrics
│   ├── reporting.py                # DataFrames, summaries, Markdown/JSON reports
│   └── ui_theme.py                 # Dashboard theme and HTML helpers
├── scripts/
│   └── generate_synthetic_data.py  # Creates data/synthetic/*.pdf and ground_truth.json
├── data/synthetic/                 # Pre-generated synthetic documents + ground truth
├── tests/                          # 26 pytest tests
├── Dockerfile, docker-compose.yml, .dockerignore   # container deployment
├── packages.txt, .python-version, .streamlit/       # Streamlit Cloud config
├── requirements.txt
├── .env.example
├── pytest.ini
├── DEPLOY.md
└── README.md
```

---

## Prerequisites

- **Python 3.10 or newer** (3.11 or 3.12 recommended)
- A **Gemini API key** from Google AI Studio: https://aistudio.google.com/app/apikey
- Internet access (Gemini API calls)
- *Optional:* **Tesseract OCR** for scanned documents (see step 5 below). Without it, scanned
  files are sent directly to Gemini, which reads them itself.

---

## Setup in VS Code

### 1. Open the project

Unzip the archive, then in VS Code choose **File → Open Folder** and select `claimsense_ai`.

### 2. Create a virtual environment

Open the integrated terminal (`Ctrl+`` ` `` or `Cmd+``) and run:

**macOS / Linux**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

**Windows (PowerShell)**
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

When prompted by VS Code, select the `.venv` interpreter (**Ctrl+Shift+P → Python: Select Interpreter**).

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure your API key

Copy the template and add your key:

**macOS / Linux:** `cp .env.example .env`  
**Windows:** `copy .env.example .env`

Edit `.env`:

```env
GEMINI_API_KEY=your_real_key_here
GEMINI_MODEL=gemini-2.5-flash
AMOUNT_TOLERANCE=0.01
DUPLICATE_NAME_THRESHOLD=0.9
```

`.env` is listed in `.gitignore`, so your key stays out of version control.

### 5. (Optional) Install Tesseract for OCR

Scanned PDFs and images are OCR'd when Tesseract is installed. The pip package is only a
wrapper, so install the engine too:

- **Windows:** download the installer from https://github.com/UB-Mannheim/tesseract/wiki and add it to `PATH`.
- **macOS:** `brew install tesseract`
- **Ubuntu/Debian:** `sudo apt install tesseract-ocr`

If Tesseract is missing, ClaimSense still works: scanned pages go to Gemini's multimodal reader.

### 6. Generate the synthetic dataset (optional)

Demo PDFs are already in `data/synthetic/`. To regenerate them:

```bash
python scripts/generate_synthetic_data.py
```

---

## Deployment

See **DEPLOY.md** for Docker, Docker Compose, Streamlit Community Cloud, and Render/Railway instructions.

## Running the application

```bash
streamlit run app.py
```

The dashboard opens at http://localhost:8501.

1. **Process tab:** upload your own claim documents and click *Process uploaded documents*, or
   click *Process demo set* to run the 13 synthetic files.
2. **Records tab:** browse every processed record, filter by status, and inspect structured JSON.
3. **Analytics tab:** KPIs and charts for pass rate, missing fields, and rule violations.
4. **Evaluation tab:** click *Run evaluation on synthetic set* to measure extraction accuracy
   and F1 against `ground_truth.json`.
5. **Reports tab:** preview the batch report and download CSV, JSON, Markdown, and evaluation CSV.

---

## Running the tests

```bash
pytest -v
```

The suite covers:

- **Models:** code normalisation and blank-to-null handling
- **Validation:** missing fields, every business rule, exact and fuzzy duplicates, status logic
- **Evaluation:** metric correctness, name tolerance, amount tolerance, extraction-failure penalty
- **Ingestion and reporting:** PDF text extraction, unsupported file rejection, summary statistics
- **Pipeline integration:** the full flow over the synthetic set, using a test double for the
  LLM so no API key is needed

---

## How evaluation works

`ground_truth.json` holds the exact values used to render each synthetic PDF. The evaluation
tab runs the real Gemini pipeline over those PDFs and compares the output with the truth:

- **Field accuracy:** exact match for IDs, codes, and dates; amounts within 1 cent; patient and
  provider names with a similarity of at least 0.9, so minor spelling variation counts as correct.
- **Document-type accuracy:** share of documents classified correctly.
- **Code F1:** set-based precision, recall, and F1 over diagnosis and procedure codes,
  micro-averaged across documents.
- **Missing-field F1:** whether the system flags exactly the required fields that are truly absent.
  This checks the detector against ground truth, not against the model's own opinion.

Extraction failures score as empty predictions, so they lower every metric. Results depend on
the Gemini model version, so record the `GEMINI_MODEL` value with any results you report.

---

## Troubleshooting

| Symptom | Fix |
|---|---|
| `GEMINI_API_KEY is not set` | Create `.env` from `.env.example` and restart Streamlit |
| `429 RESOURCE_EXHAUSTED` | Free-tier rate limit reached; wait a minute and process fewer files at a time |
| `ModuleNotFoundError: src` when running pytest | Run `pytest` from the project root (`pytest.ini` sets the path) |
| Scanned PDFs show method `gemini_multimodal` | Expected when Tesseract is not installed; results still come from Gemini |
| Streamlit cannot find `app.py` | Run `streamlit run app.py` from the project root folder |

---

## Limitations and next steps

- Extraction quality depends on the LLM and the document layout. The evaluation tab shows where it
  is weak; use it to compare prompt or model changes.
- Duplicate detection covers only records in the current session. Persisting records to SQLite or
  a database would extend it across sessions.
- Synthetic documents are clean, machine-generated PDFs. Real claims include handwriting, skewed
  scans, and more varied layouts, so accuracy on real data will be lower.
- Business rules are illustrative. Production claims processing needs payer-specific policies and
  code-set versions (for example, the full ICD-10-CM and CPT licences).
- This is a portfolio project, not a clinical or payment system. Do not process real patient data
  without appropriate privacy, security, and compliance controls (for example HIPAA).

---

## Tech stack

Python · Google Gemini API (`google-genai`) · PyMuPDF · Tesseract OCR via pytesseract ·
Pydantic v2 · Pandas · Streamlit · pytest · python-dotenv
