from __future__ import annotations

import re

ISIN_RE = re.compile(r"^[A-Z]{2}[A-Z0-9]{9}[0-9]$")
INVALID_SHEET_CHARS_RE = re.compile(r"[\\/*?:\[\]]")


def is_isin(value: str | None) -> bool:
    if value is None:
        return False
    return bool(ISIN_RE.fullmatch(value.strip().upper()))


def normalize_text(value: object) -> str:
    text = str(value).lower()
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def safe_excel_sheet_name(value: str, prefix: str = "") -> str:
    clean_value = INVALID_SHEET_CHARS_RE.sub("_", str(value)).strip() or "Sheet"
    return f"{prefix}{clean_value}"[:31]
