"""Document ingestion: native PDF text, OCR for scanned pages and images."""
from __future__ import annotations

import io
from pathlib import Path

import pymupdf
from PIL import Image

MIN_TEXT_CHARS = 40
MIME_TYPES = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".tif": "image/tiff",
    ".tiff": "image/tiff",
    ".txt": "text/plain",
}
IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".tif", ".tiff"}


def mime_for(filename: str) -> str:
    return MIME_TYPES.get(Path(filename).suffix.lower(), "application/octet-stream")


def _ocr(image: Image.Image) -> str:
    """Run Tesseract OCR. Returns '' when the Tesseract binary is unavailable,
    in which case the pipeline falls back to Gemini's multimodal reading."""
    try:
        import pytesseract

        return pytesseract.image_to_string(image)
    except Exception:
        return ""


def extract_text(filename: str, data: bytes) -> tuple[str, str]:
    """Return (text, method) where method is pymupdf | ocr | plaintext."""
    suffix = Path(filename).suffix.lower()

    if suffix == ".pdf":
        pdf = pymupdf.open(stream=data, filetype="pdf")
        chunks: list[str] = []
        used_ocr = False
        for page in pdf:
            text = page.get_text("text").strip()
            if len(text) < MIN_TEXT_CHARS:  # scanned page -> rasterise and OCR
                pixmap = page.get_pixmap(dpi=300)
                text = _ocr(Image.open(io.BytesIO(pixmap.tobytes("png")))).strip()
                used_ocr = True
            if text:
                chunks.append(text)
        pdf.close()
        return "\n\n".join(chunks), ("ocr" if used_ocr else "pymupdf")

    if suffix in IMAGE_EXTENSIONS:
        image = Image.open(io.BytesIO(data))
        return _ocr(image).strip(), "ocr"

    if suffix == ".txt":
        return data.decode("utf-8", errors="replace"), "plaintext"

    raise ValueError(f"Unsupported file type: {suffix or 'unknown'}")
