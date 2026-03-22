from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class Transaction(BaseModel):
    model_config = ConfigDict(extra="ignore")

    date: str
    description: str
    amount: float
    balance: float
    category: str = "Uncategorised"
    is_anomaly: bool = False
    anomaly_score: float = 0.0


class UploadResponse(BaseModel):
    transactions: list[Transaction]
    total_income: float
    total_spending: float
    month: str


class ReportRequest(BaseModel):
    month: str = Field(min_length=1)


class AnomalyResponse(BaseModel):
    anomalies: list[Transaction]
