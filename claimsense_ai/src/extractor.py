"""LLM extraction layer: sends document text or raw bytes to Gemini and parses
the response into a validated ClaimDocument."""
from __future__ import annotations

import time

from google import genai
from google.genai import types

from .models import ClaimDocument


class ExtractionError(RuntimeError):
    """Raised when extraction cannot produce a valid ClaimDocument."""


SYSTEM_PROMPT = """You are ClaimSense, an expert medical-claims document parser.
Extract information from the healthcare document and return ONLY one JSON object with keys:
- document_type: one of claim_form, discharge_summary, lab_report, invoice, unknown
- patient_name, patient_dob (YYYY-MM-DD), member_id, provider_name, claim_number
- date_of_service (YYYY-MM-DD)
- diagnosis_codes: ICD-10-CM codes such as "I10" or "E11.9"
- procedure_codes: CPT or HCPCS codes such as "99213"
- line_items: array of {description, code, amount}
- total_amount: number exactly as printed on the document
- currency: ISO 4217 code

Rules:
1. Copy values exactly as printed. Never infer or invent a value.
2. Use null for an absent scalar field and [] for an absent list.
3. Convert every date to YYYY-MM-DD.
4. Amounts are plain numbers with no currency symbol or thousands separator.
5. Do not calculate totals yourself; report the printed total."""

USER_INSTRUCTION = "Extract the structured JSON for the medical document below."


class GeminiExtractor:
    def __init__(self, api_key: str, model: str = "gemini-2.5-flash", max_retries: int = 3):
        if not api_key:
            raise ExtractionError(
                "GEMINI_API_KEY is not set. Copy .env.example to .env and add your key."
            )
        self._client = genai.Client(api_key=api_key)
        self._model = model
        self._max_retries = max_retries

    def extract(
        self,
        text: str | None = None,
        file_bytes: bytes | None = None,
        mime_type: str | None = None,
    ) -> ClaimDocument:
        if text:
            contents = [f"{USER_INSTRUCTION}\n\nDOCUMENT TEXT:\n{text}"]
        elif file_bytes and mime_type:
            contents = [
                USER_INSTRUCTION,
                types.Part.from_bytes(data=file_bytes, mime_type=mime_type),
            ]
        else:
            raise ValueError("Provide either text or file_bytes with mime_type.")

        config = types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            response_mime_type="application/json",
            temperature=0.0,
        )

        last_error: Exception | None = None
        for attempt in range(1, self._max_retries + 1):
            try:
                response = self._client.models.generate_content(
                    model=self._model, contents=contents, config=config
                )
                if not response.text:
                    raise ExtractionError("Gemini returned an empty response.")
                return ClaimDocument.model_validate_json(response.text)
            except Exception as exc:  # API errors and schema validation both retry
                last_error = exc
                if attempt < self._max_retries:
                    time.sleep(2 ** attempt)
        raise ExtractionError(f"Extraction failed after {self._max_retries} attempts: {last_error}")
