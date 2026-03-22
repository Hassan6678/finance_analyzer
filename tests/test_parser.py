from __future__ import annotations

from pathlib import Path

import pandas as pd

from app.anomaly import detect_anomalies
from app.categoriser import categorise
from app.parser import parse_csv, parse_pdf


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"


def test_parse_csv_returns_dataframe() -> None:
    dataframe = parse_csv(str(DATA_DIR / "sample_jan.csv"))

    assert isinstance(dataframe, pd.DataFrame)
    assert not dataframe.empty
    assert {"date", "description", "amount", "balance"}.issubset(dataframe.columns)


def test_parse_pdf_returns_string() -> None:
    text = parse_pdf(str(DATA_DIR / "sample_jan.pdf"))

    assert isinstance(text, str)
    assert "Northbridge Bank" in text
    assert "Payroll ACME Ltd Jan Salary" in text


def test_categorise_keywords_match() -> None:
    transactions = [
        {
            "date": "2024-01-05",
            "description": "Tesco Superstore",
            "amount": -42.30,
            "balance": 1204.50,
        }
    ]

    enriched = categorise(transactions)

    assert enriched[0]["category"] == "Groceries"


def test_anomaly_flags_duplicate() -> None:
    transactions = [
        {
            "date": "2024-01-01",
            "description": "Tesco Superstore",
            "amount": -35.50,
            "balance": 1000.00,
            "category": "Groceries",
        },
        {
            "date": "2024-01-02",
            "description": "Uber Trip",
            "amount": -12.00,
            "balance": 988.00,
            "category": "Transport",
        },
        {
            "date": "2024-01-03",
            "description": "Tesco Superstore",
            "amount": -35.50,
            "balance": 952.50,
            "category": "Groceries",
        },
        {
            "date": "2024-01-15",
            "description": "Salary ACME Ltd",
            "amount": 3200.00,
            "balance": 4152.50,
            "category": "Salary",
        },
    ]

    results = detect_anomalies(transactions)
    duplicate = next(item for item in results if item["date"] == "2024-01-03")

    assert duplicate["is_anomaly"] is True
    assert duplicate["duplicate_flag"] is True
