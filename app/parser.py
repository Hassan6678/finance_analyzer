from __future__ import annotations

from pathlib import Path

import fitz
import pandas as pd
import pdfplumber


REQUIRED_COLUMNS = ["date", "description", "amount", "balance"]


def parse_pdf(filepath: str) -> str:
    """Extract raw text from a statement PDF."""
    path = _validate_input_path(filepath, expected_suffix=".pdf")

    try:
        text = _extract_with_pdfplumber(path)
        if text.strip():
            return text
    except Exception:
        # Fall back to PyMuPDF when pdfplumber cannot read the PDF reliably.
        pass

    try:
        text = _extract_with_pymupdf(path)
        if text.strip():
            return text
    except Exception as exc:
        raise ValueError(f"Unable to read PDF file '{path}'.") from exc

    raise ValueError(f"PDF file '{path}' did not contain readable text.")


def parse_csv(filepath: str) -> pd.DataFrame:
    """Read a statement CSV and return a normalized DataFrame."""
    path = _validate_input_path(filepath, expected_suffix=".csv")

    try:
        dataframe = pd.read_csv(path)
    except Exception as exc:
        raise ValueError(f"Unable to read CSV file '{path}'.") from exc

    missing_columns = [column for column in REQUIRED_COLUMNS if column not in dataframe.columns]
    if missing_columns:
        missing = ", ".join(missing_columns)
        raise ValueError(
            f"CSV file '{path}' is missing required columns: {missing}. "
            f"Expected at least: {', '.join(REQUIRED_COLUMNS)}."
        )

    normalized = dataframe.copy()
    normalized["date"] = normalized["date"].astype(str).str.strip()
    normalized["description"] = normalized["description"].astype(str).str.strip()

    for column in ("amount", "balance"):
        normalized[column] = pd.to_numeric(normalized[column], errors="coerce")

    if normalized["date"].eq("").any():
        raise ValueError(f"CSV file '{path}' contains blank values in the 'date' column.")
    if normalized["description"].eq("").any():
        raise ValueError(f"CSV file '{path}' contains blank values in the 'description' column.")
    if normalized[["amount", "balance"]].isna().any().any():
        raise ValueError(f"CSV file '{path}' contains non-numeric values in 'amount' or 'balance'.")

    return normalized


def _validate_input_path(filepath: str, expected_suffix: str) -> Path:
    path = Path(filepath)
    if not path.exists():
        raise ValueError(f"File not found: '{path}'.")
    if path.is_dir():
        raise ValueError(f"Expected a file but received a directory: '{path}'.")
    if path.suffix.lower() != expected_suffix:
        raise ValueError(f"Expected a {expected_suffix} file but received '{path.suffix or 'no extension'}'.")
    return path


def _extract_with_pdfplumber(path: Path) -> str:
    pages: list[str] = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text() or ""
            if page_text.strip():
                pages.append(page_text)
    return "\n".join(pages).strip()


def _extract_with_pymupdf(path: Path) -> str:
    pages: list[str] = []
    with fitz.open(path) as pdf:
        for page in pdf:
            page_text = page.get_text("text") or ""
            if page_text.strip():
                pages.append(page_text)
    return "\n".join(pages).strip()
