from __future__ import annotations

import json
import os
from typing import Any

from ollama import Client, ResponseError


DEFAULT_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2")
DEFAULT_HOST = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434")
MAX_RETRIES = 3
REQUIRED_KEYS = ("date", "description", "amount", "balance")


def extract_transactions(raw_text: str) -> list[dict[str, Any]]:
    """Use a local Ollama model to turn raw statement text into transaction rows."""
    if not raw_text or not raw_text.strip():
        raise ValueError("raw_text must be a non-empty string.")

    client = Client(host=DEFAULT_HOST)
    last_error: Exception | None = None

    for attempt in range(1, MAX_RETRIES + 1):
        prompt = _build_prompt(raw_text=raw_text, attempt=attempt)

        try:
            response = client.chat(
                model=DEFAULT_MODEL,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You extract bank transactions. "
                            "Return only a valid JSON array. "
                            "Do not include markdown, prose, or code fences."
                        ),
                    },
                    {"role": "user", "content": prompt},
                ],
                options={"temperature": 0.1},
            )
            content = response["message"]["content"]
            transactions = _parse_response(content)
            return _normalize_transactions(transactions)
        except (ResponseError, ConnectionError, OSError, KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
            last_error = exc

    raise ValueError(
        f"Failed to extract valid transactions from Ollama after {MAX_RETRIES} attempts. "
        f"Last error: {last_error}"
    ) from last_error


def _build_prompt(raw_text: str, attempt: int) -> str:
    retry_instruction = ""
    if attempt > 1:
        retry_instruction = (
            "\nPrevious output was invalid. "
            "Retry and return ONLY a valid JSON array with no surrounding text."
        )

    return (
        "Extract every transaction from the bank statement text below.\n"
        "Rules:\n"
        "- Return ONLY a valid JSON array.\n"
        "- Each item must contain exactly these keys: date, description, amount, balance.\n"
        "- date must be YYYY-MM-DD.\n"
        "- description must be a string.\n"
        "- amount must be a number where debits are negative and credits are positive.\n"
        "- balance must be a number.\n"
        "- If there are no transactions, return [].\n"
        "- Do not output markdown fences.\n"
        "- Do not output explanations.\n"
        f"{retry_instruction}\n\n"
        "Statement text:\n"
        f"{raw_text}"
    )


def _parse_response(content: str) -> list[dict[str, Any]]:
    cleaned = content.strip()

    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`").strip()
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:].strip()

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        parsed = json.loads(_extract_json_array(cleaned))

    if not isinstance(parsed, list):
        raise ValueError("Model response was not a JSON array.")
    return parsed


def _extract_json_array(content: str) -> str:
    start = content.find("[")
    end = content.rfind("]")
    if start == -1 or end == -1 or end <= start:
        raise ValueError("Could not locate a JSON array in the model response.")
    return content[start : end + 1]


def _normalize_transactions(transactions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    normalized: list[dict[str, Any]] = []

    for index, transaction in enumerate(transactions):
        if not isinstance(transaction, dict):
            raise ValueError(f"Transaction at index {index} is not an object.")

        missing_keys = [key for key in REQUIRED_KEYS if key not in transaction]
        if missing_keys:
            raise ValueError(f"Transaction at index {index} is missing keys: {', '.join(missing_keys)}.")

        normalized.append(
            {
                "date": str(transaction["date"]).strip(),
                "description": str(transaction["description"]).strip(),
                "amount": float(transaction["amount"]),
                "balance": float(transaction["balance"]),
            }
        )

    return normalized
