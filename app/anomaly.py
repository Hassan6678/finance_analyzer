from __future__ import annotations

from datetime import datetime
from typing import Any

import numpy as np
from sklearn.ensemble import IsolationForest


def detect_anomalies(transactions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Mark anomalous and duplicate transactions."""
    if not isinstance(transactions, list):
        raise ValueError("transactions must be a list of dictionaries.")
    if not transactions:
        return []

    normalized = [_normalize_transaction(transaction, index) for index, transaction in enumerate(transactions)]
    ordered = sorted(normalized, key=lambda item: item["_parsed_date"])

    last_seen_by_category: dict[str, datetime] = {}
    seen_description_amount: list[dict[str, Any]] = []

    for transaction in ordered:
        category = transaction.get("category", "Uncategorised")
        current_date = transaction["_parsed_date"]
        previous_date = last_seen_by_category.get(category)
        if previous_date is None:
            days_since_last_same_category = 30
        else:
            days_since_last_same_category = max((current_date - previous_date).days, 0)
        transaction["_days_since_last_same_category"] = days_since_last_same_category
        last_seen_by_category[category] = current_date

        transaction["_is_duplicate"] = _is_duplicate_transaction(transaction, seen_description_amount)
        seen_description_amount.append(transaction)

    features = np.array(
        [
            [
                float(transaction["amount"]),
                float(transaction["_parsed_date"].weekday()),
                float(transaction["_days_since_last_same_category"]),
            ]
            for transaction in ordered
        ]
    )

    if len(ordered) < 2:
        predicted_flags = np.ones(len(ordered), dtype=int)
        raw_scores = np.zeros(len(ordered), dtype=float)
    else:
        contamination = min(max(1 / len(ordered), 0.05), 0.2)
        model = IsolationForest(
            n_estimators=200,
            contamination=contamination,
            random_state=42,
        )
        predicted_flags = model.fit_predict(features)
        raw_scores = model.decision_function(features)

    enriched: list[dict[str, Any]] = []
    for transaction, predicted_flag, raw_score in zip(ordered, predicted_flags, raw_scores):
        is_model_anomaly = predicted_flag == -1
        is_duplicate = bool(transaction["_is_duplicate"])
        enriched_transaction = {
            key: value
            for key, value in transaction.items()
            if not key.startswith("_")
        }
        enriched_transaction["is_anomaly"] = bool(is_model_anomaly or is_duplicate)
        enriched_transaction["anomaly_score"] = round(float(-raw_score), 6)
        if is_duplicate:
            enriched_transaction["duplicate_flag"] = True
        enriched.append(enriched_transaction)

    return enriched


def _normalize_transaction(transaction: dict[str, Any], index: int) -> dict[str, Any]:
    if not isinstance(transaction, dict):
        raise ValueError(f"Transaction at index {index} is not a dictionary.")

    missing_fields = [field for field in ("date", "description", "amount") if field not in transaction]
    if missing_fields:
        raise ValueError(f"Transaction at index {index} is missing fields: {', '.join(missing_fields)}.")

    normalized = dict(transaction)
    normalized["date"] = str(transaction["date"]).strip()
    normalized["description"] = str(transaction["description"]).strip()
    normalized["amount"] = float(transaction["amount"])
    normalized["_parsed_date"] = datetime.fromisoformat(normalized["date"])
    return normalized


def _is_duplicate_transaction(
    current_transaction: dict[str, Any],
    historical_transactions: list[dict[str, Any]],
) -> bool:
    current_description = current_transaction["description"].casefold()
    current_amount = float(current_transaction["amount"])
    current_date = current_transaction["_parsed_date"]

    for previous_transaction in historical_transactions:
        same_description = previous_transaction["description"].casefold() == current_description
        same_amount = float(previous_transaction["amount"]) == current_amount
        day_gap = abs((current_date - previous_transaction["_parsed_date"]).days)

        if same_description and same_amount and day_gap <= 3:
            return True

    return False
