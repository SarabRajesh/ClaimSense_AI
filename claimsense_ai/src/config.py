"""Runtime configuration loaded from environment variables / .env."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str
    gemini_model: str
    amount_tolerance: float
    duplicate_name_threshold: float


def get_settings() -> Settings:
    return Settings(
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip(),
        amount_tolerance=float(os.getenv("AMOUNT_TOLERANCE", "0.01")),
        duplicate_name_threshold=float(os.getenv("DUPLICATE_NAME_THRESHOLD", "0.9")),
    )
