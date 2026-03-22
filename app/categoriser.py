from __future__ import annotations

import os
from typing import Any

from ollama import Client, ResponseError


DEFAULT_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2")
DEFAULT_HOST = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434")

CATEGORY_KEYWORDS: dict[str, tuple[str, ...]] = {
    "Groceries": ("tesco", "sainsbury", "asda", "waitrose", "lidl", "aldi", "morrisons", "co-op", "whole foods"),
    "Transport": ("uber", "lyft", "bus", "train", "tfl", "petrol", "bp", "shell", "esso", "parking", "trainline"),
    "Dining": ("restaurant", "cafe", "coffee", "mcdonalds", "kfc", "pizza", "deliveroo", "just eat", "pret", "nando"),
    "Utilities": ("british gas", "eon", "octopus energy", "thames water", "ee", "o2", "vodafone", "bt", "sky", "virgin media"),
    "Salary": ("salary", "wages", "payroll", "bacs credit", "direct credit", "pay day"),
    "Rent/Mortgage": ("rent", "mortgage", "landlord", "rightmove", "lettings", "city lettings"),
    "Entertainment": ("netflix", "spotify", "cinema", "steam", "amazon prime", "disney", "xbox", "playstation"),
    "Healthcare": ("boots", "pharmacy", "nhs", "dentist", "gym", "virgin active", "health centre", "optician"),
    "Shopping": ("amazon", "ebay", "etsy", "zara", "h&m", "nike", "argos", "ikea"),
    "Insurance": ("insurance", "aviva", "axa", "admiral", "direct line"),
    "Education": ("udemy", "coursera", "student loan", "tuition", "exam fee"),
    "Travel": ("airbnb", "booking.com", "easyjet", "ryanair", "hotel", "holiday"),
    "Cash Withdrawal": ("atm", "cash withdrawal", "cashpoint"),
    "Transfers": ("bank transfer", "faster payment", "standing order", "transfer"),
    "Fees": ("fee", "charge", "overdraft", "interest"),
    "Subscriptions": ("subscription", "apple.com/bill", "google *", "youtube premium", "dropbox"),
    "Savings": ("savings", "isa", "investment", "vanguard", "nutmeg"),
}

ALLOWED_CATEGORIES = tuple(CATEGORY_KEYWORDS.keys())


def categorise(transactions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Add a category to each transaction using keywords, then Ollama fallback."""
    if not isinstance(transactions, list):
        raise ValueError("transactions must be a list of dictionaries.")

    client = Client(host=DEFAULT_HOST)
    enriched_transactions: list[dict[str, Any]] = []

    for index, transaction in enumerate(transactions):
        if not isinstance(transaction, dict):
            raise ValueError(f"Transaction at index {index} is not a dictionary.")

        description = str(transaction.get("description", "")).strip()
        if not description:
            raise ValueError(f"Transaction at index {index} is missing a description.")

        category = _match_category(description) or _classify_with_ollama(client, description)

        enriched = dict(transaction)
        enriched["category"] = category
        enriched_transactions.append(enriched)

    return enriched_transactions


def _match_category(description: str) -> str | None:
    normalized = description.casefold()
    for category, keywords in CATEGORY_KEYWORDS.items():
        if any(keyword in normalized for keyword in keywords):
            return category
    return None


def _classify_with_ollama(client: Client, description: str) -> str:
    prompt = (
        "Classify this bank transaction description into exactly one category from this list:\n"
        f"{', '.join(ALLOWED_CATEGORIES)}\n\n"
        "Rules:\n"
        "- Return only the category name.\n"
        "- Do not explain your answer.\n"
        "- Choose the closest match from the list only.\n\n"
        f"Transaction description: {description}"
    )

    try:
        response = client.chat(
            model=DEFAULT_MODEL,
            messages=[
                {
                    "role": "system",
                    "content": "You are a financial transaction categorisation assistant.",
                },
                {"role": "user", "content": prompt},
            ],
            options={"temperature": 0.1},
        )
    except (ResponseError, ConnectionError, OSError) as exc:
        raise ValueError(f"Failed to classify description with Ollama: {description}") from exc

    content = response["message"]["content"].strip()
    category = _clean_llm_category(content)
    if category not in ALLOWED_CATEGORIES:
        raise ValueError(f"Ollama returned an unsupported category '{content}' for '{description}'.")
    return category


def _clean_llm_category(content: str) -> str:
    cleaned = content.strip().strip("`").strip()
    if cleaned.lower().startswith("category:"):
        cleaned = cleaned.split(":", 1)[1].strip()
    return cleaned
