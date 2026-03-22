from __future__ import annotations

import json
import os
import shutil
from collections import Counter
from pathlib import Path
from typing import Any

import nbformat
from jupyter_core import paths as jupyter_paths
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from nbconvert import HTMLExporter
from nbconvert.preprocessors import ExecutePreprocessor

from app.anomaly import detect_anomalies
from app.categoriser import categorise
from app.llm_extractor import extract_transactions
from app.parser import parse_csv, parse_pdf
from app.schemas import AnomalyResponse, Transaction, UploadResponse


ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
UPLOAD_DIR = DATA_DIR / "uploads"
REPORT_DIR = DATA_DIR / "reports"
JUPYTER_RUNTIME_DIR = DATA_DIR / ".jupyter_runtime"
LAST_TRANSACTIONS_PATH = DATA_DIR / "last_transactions.json"
NOTEBOOK_PATH = ROOT_DIR / "notebooks" / "monthly_report.ipynb"

app = FastAPI(title="Finance Analyzer", version="0.1.0")

LAST_UPLOAD_STATE: dict[str, Any] = {
    "transactions": [],
    "anomalies": [],
    "summary": {},
    "month": None,
    "total_income": 0.0,
    "total_spending": 0.0,
}


@app.post("/upload", response_model=UploadResponse)
async def upload_statement(file: UploadFile = File(...)) -> UploadResponse:
    if not file.filename:
        raise HTTPException(status_code=400, detail="Uploaded file must have a filename.")

    suffix = Path(file.filename).suffix.lower()
    if suffix not in {".pdf", ".csv"}:
        raise HTTPException(status_code=400, detail="Only PDF and CSV uploads are supported.")

    saved_path = _save_upload_file(file)

    try:
        if suffix == ".pdf":
            raw_text = parse_pdf(str(saved_path))
            extracted_transactions = extract_transactions(raw_text)
        else:
            dataframe = parse_csv(str(saved_path))
            extracted_transactions = dataframe[["date", "description", "amount", "balance"]].to_dict(orient="records")

        categorised_transactions = categorise(extracted_transactions)
        anomalous_transactions = detect_anomalies(categorised_transactions)
        month = _infer_month(anomalous_transactions)
        total_income = round(sum(float(item["amount"]) for item in anomalous_transactions if float(item["amount"]) > 0), 2)
        total_spending = round(
            abs(sum(float(item["amount"]) for item in anomalous_transactions if float(item["amount"]) < 0)),
            2,
        )

        LAST_UPLOAD_STATE["transactions"] = anomalous_transactions
        LAST_UPLOAD_STATE["anomalies"] = [item for item in anomalous_transactions if item.get("is_anomaly")]
        LAST_UPLOAD_STATE["summary"] = _build_summary(anomalous_transactions)
        LAST_UPLOAD_STATE["month"] = month
        LAST_UPLOAD_STATE["total_income"] = total_income
        LAST_UPLOAD_STATE["total_spending"] = total_spending

        _persist_last_transactions(anomalous_transactions)

        validated_transactions = [Transaction.model_validate(item) for item in anomalous_transactions]
        return UploadResponse(
            transactions=validated_transactions,
            total_income=total_income,
            total_spending=total_spending,
            month=month,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Unexpected processing error: {exc}") from exc


@app.get("/report/{month}")
async def render_report(month: str) -> FileResponse:
    if not LAST_UPLOAD_STATE["transactions"]:
        raise HTTPException(status_code=404, detail="No uploaded transactions available. Upload a file first.")
    if not NOTEBOOK_PATH.exists():
        raise HTTPException(
            status_code=404,
            detail="Report notebook not found. Create notebooks/monthly_report.ipynb in Step 8 first.",
        )

    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    output_html = REPORT_DIR / f"{month}.html"
    executed_notebook_path = REPORT_DIR / f"{month}.executed.ipynb"

    try:
        with NOTEBOOK_PATH.open("r", encoding="utf-8") as notebook_file:
            notebook = nbformat.read(notebook_file, as_version=4)

        previous_month = os.environ.get("REPORT_MONTH")
        previous_transactions_path = os.environ.get("LAST_TRANSACTIONS_PATH")
        previous_jupyter_runtime_dir = os.environ.get("JUPYTER_RUNTIME_DIR")
        previous_insecure_writes = os.environ.get("JUPYTER_ALLOW_INSECURE_WRITES")
        previous_allow_insecure_writes = jupyter_paths.allow_insecure_writes
        os.environ["REPORT_MONTH"] = month
        os.environ["LAST_TRANSACTIONS_PATH"] = str(LAST_TRANSACTIONS_PATH)
        JUPYTER_RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
        os.environ["JUPYTER_RUNTIME_DIR"] = str(JUPYTER_RUNTIME_DIR)
        # Windows notebook execution can fail when Jupyter cannot lock down ACLs in this environment.
        os.environ["JUPYTER_ALLOW_INSECURE_WRITES"] = "true"
        jupyter_paths.allow_insecure_writes = True

        try:
            executor = ExecutePreprocessor(timeout=600, kernel_name="python3")
            executed_notebook, _ = executor.preprocess(
                notebook,
                resources={"metadata": {"path": str(NOTEBOOK_PATH.parent)}},
            )
        finally:
            if previous_month is None:
                os.environ.pop("REPORT_MONTH", None)
            else:
                os.environ["REPORT_MONTH"] = previous_month

            if previous_transactions_path is None:
                os.environ.pop("LAST_TRANSACTIONS_PATH", None)
            else:
                os.environ["LAST_TRANSACTIONS_PATH"] = previous_transactions_path

            if previous_jupyter_runtime_dir is None:
                os.environ.pop("JUPYTER_RUNTIME_DIR", None)
            else:
                os.environ["JUPYTER_RUNTIME_DIR"] = previous_jupyter_runtime_dir

            if previous_insecure_writes is None:
                os.environ.pop("JUPYTER_ALLOW_INSECURE_WRITES", None)
            else:
                os.environ["JUPYTER_ALLOW_INSECURE_WRITES"] = previous_insecure_writes

            jupyter_paths.allow_insecure_writes = previous_allow_insecure_writes

        with executed_notebook_path.open("w", encoding="utf-8") as executed_file:
            nbformat.write(executed_notebook, executed_file)

        exporter = HTMLExporter()
        html_body, _ = exporter.from_notebook_node(executed_notebook)
        output_html.write_text(html_body, encoding="utf-8")
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to generate report: {exc}") from exc

    return FileResponse(output_html, media_type="text/html", filename=output_html.name)


@app.get("/anomalies", response_model=AnomalyResponse)
async def get_anomalies() -> AnomalyResponse:
    if not LAST_UPLOAD_STATE["transactions"]:
        raise HTTPException(status_code=404, detail="No uploaded transactions available. Upload a file first.")

    anomalies = [Transaction.model_validate(item) for item in LAST_UPLOAD_STATE["anomalies"]]
    return AnomalyResponse(anomalies=anomalies)


@app.get("/summary")
async def get_summary() -> dict[str, Any]:
    if not LAST_UPLOAD_STATE["transactions"]:
        raise HTTPException(status_code=404, detail="No uploaded transactions available. Upload a file first.")
    return {
        "month": LAST_UPLOAD_STATE["month"],
        "total_income": LAST_UPLOAD_STATE["total_income"],
        "total_spending": LAST_UPLOAD_STATE["total_spending"],
        "category_breakdown": LAST_UPLOAD_STATE["summary"],
    }


def _save_upload_file(file: UploadFile) -> Path:
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    destination = UPLOAD_DIR / Path(file.filename or "upload").name

    with destination.open("wb") as output_file:
        shutil.copyfileobj(file.file, output_file)

    return destination


def _persist_last_transactions(transactions: list[dict[str, Any]]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    LAST_TRANSACTIONS_PATH.write_text(json.dumps(transactions, indent=2), encoding="utf-8")


def _infer_month(transactions: list[dict[str, Any]]) -> str:
    if not transactions:
        return "unknown"

    month_counter = Counter(str(item["date"])[:7] for item in transactions if item.get("date"))
    if not month_counter:
        return "unknown"
    return month_counter.most_common(1)[0][0]


def _build_summary(transactions: list[dict[str, Any]]) -> dict[str, dict[str, float | int]]:
    summary: dict[str, dict[str, float | int]] = {}

    for transaction in transactions:
        category = str(transaction.get("category", "Uncategorised"))
        amount = float(transaction.get("amount", 0.0))
        category_bucket = summary.setdefault(
            category,
            {
                "count": 0,
                "net_total": 0.0,
                "spending_total": 0.0,
                "income_total": 0.0,
            },
        )
        category_bucket["count"] += 1
        category_bucket["net_total"] = round(float(category_bucket["net_total"]) + amount, 2)
        if amount < 0:
            category_bucket["spending_total"] = round(float(category_bucket["spending_total"]) + abs(amount), 2)
        else:
            category_bucket["income_total"] = round(float(category_bucket["income_total"]) + amount, 2)

    return summary
