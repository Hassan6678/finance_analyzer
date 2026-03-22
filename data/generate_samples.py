from __future__ import annotations

import calendar
import csv
import random
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

from faker import Faker
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas


fake = Faker("en_GB")
random.seed(42)
Faker.seed(42)

OUTPUT_DIR = Path(__file__).resolve().parent
ACCOUNT_HOLDER = "Jordan Smith"
BANK_NAME = "Northbridge Bank"
ACCOUNT_NUMBER = "12345678"
SORT_CODE = "20-45-78"
STARTING_BALANCE = 1450.00


@dataclass(frozen=True)
class CategoryTemplate:
    name: str
    amount_range: tuple[float, float]
    merchants: tuple[str, ...]
    balance_effect: str
    weight: int


CATEGORY_TEMPLATES: tuple[CategoryTemplate, ...] = (
    CategoryTemplate("Groceries", (8.50, 86.00), ("Tesco Superstore", "Sainsbury's", "Aldi", "Lidl", "Waitrose"), "debit", 10),
    CategoryTemplate("Transport", (2.80, 72.00), ("Uber", "TfL", "Shell", "BP", "Trainline", "Parking Charge"), "debit", 7),
    CategoryTemplate("Dining", (6.90, 58.00), ("Pret A Manger", "Costa Coffee", "Nando's", "Deliveroo", "Just Eat"), "debit", 7),
    CategoryTemplate("Utilities", (28.00, 165.00), ("British Gas", "Thames Water", "Octopus Energy", "EE Mobile", "Virgin Media"), "debit", 4),
    CategoryTemplate("Salary", (2100.00, 3850.00), ("Payroll ACME Ltd", "BACS Salary", "Direct Credit Horizon Labs"), "credit", 1),
    CategoryTemplate("Rent", (750.00, 1450.00), ("City Lettings", "Monthly Rent", "Urban Homes Ltd"), "debit", 1),
    CategoryTemplate("Entertainment", (7.99, 44.99), ("Netflix", "Spotify", "Vue Cinema", "Steam Purchase", "Amazon Prime"), "debit", 5),
    CategoryTemplate("Healthcare", (9.50, 95.00), ("Boots Pharmacy", "NHS Dental", "PureGym", "Health Centre"), "debit", 3),
)


def choose_template() -> CategoryTemplate:
    return random.choices(CATEGORY_TEMPLATES, weights=[item.weight for item in CATEGORY_TEMPLATES], k=1)[0]


def signed_amount(template: CategoryTemplate) -> float:
    amount = round(random.uniform(*template.amount_range), 2)
    return amount if template.balance_effect == "credit" else -amount


def make_transaction(txn_date: date, balance: float) -> dict[str, str | float]:
    template = choose_template()
    amount = signed_amount(template)
    description = random.choice(template.merchants)

    if template.name == "Salary":
        description = f"{description} {calendar.month_abbr[txn_date.month]} Salary"
    elif template.name == "Rent":
        description = f"{description} Rent"

    balance = round(balance + amount, 2)
    return {
        "date": txn_date.isoformat(),
        "description": description,
        "category": template.name,
        "amount": amount,
        "balance": balance,
    }


def build_month_transactions(year: int, month: int, count: int) -> list[dict[str, str | float]]:
    month_days = calendar.monthrange(year, month)[1]
    chosen_days = sorted(random.randint(1, month_days) for _ in range(count))
    balance = STARTING_BALANCE + random.uniform(-250.00, 300.00)
    transactions: list[dict[str, str | float]] = []

    for day in chosen_days:
        txn_date = date(year, month, day)
        transactions.append(make_transaction(txn_date, balance))
        balance = float(transactions[-1]["balance"])

    # Ensure each month has a salary and rent event.
    salary_day = date(year, month, 1 if month != 2 else 2)
    rent_day = date(year, month, min(3, month_days))

    transactions.append(
        {
            "date": salary_day.isoformat(),
            "description": f"Payroll ACME Ltd {calendar.month_abbr[month]} Salary",
            "category": "Salary",
            "amount": round(random.uniform(2400.00, 3400.00), 2),
            "balance": 0.0,
        }
    )
    transactions.append(
        {
            "date": rent_day.isoformat(),
            "description": "City Lettings Rent",
            "category": "Rent",
            "amount": -round(random.uniform(850.00, 1250.00), 2),
            "balance": 0.0,
        }
    )

    transactions.sort(key=lambda item: (item["date"], item["description"]))

    running_balance = STARTING_BALANCE + random.uniform(-150.00, 150.00)
    for transaction in transactions:
        running_balance = round(running_balance + float(transaction["amount"]), 2)
        transaction["balance"] = running_balance

    return transactions


def write_csv(transactions: list[dict[str, str | float]], destination: Path) -> None:
    with destination.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=["date", "description", "category", "amount", "balance"])
        writer.writeheader()
        writer.writerows(transactions)


def draw_pdf(transactions: list[dict[str, str | float]], destination: Path, statement_month: str) -> None:
    pdf = canvas.Canvas(str(destination), pagesize=A4)
    width, height = A4
    top_y = height - 20 * mm

    def draw_header(page_number: int) -> float:
        pdf.setFont("Helvetica-Bold", 18)
        pdf.setFillColor(colors.HexColor("#173f5f"))
        pdf.drawString(18 * mm, top_y, BANK_NAME)
        pdf.setFont("Helvetica", 10)
        pdf.setFillColor(colors.black)
        pdf.drawString(18 * mm, top_y - 7 * mm, f"Statement period: {statement_month}")
        pdf.drawString(18 * mm, top_y - 12 * mm, f"Account holder: {ACCOUNT_HOLDER}")
        pdf.drawString(18 * mm, top_y - 17 * mm, f"Account number: {ACCOUNT_NUMBER}    Sort code: {SORT_CODE}")
        pdf.drawRightString(width - 18 * mm, top_y - 7 * mm, f"Page {page_number}")

        y = top_y - 28 * mm
        pdf.setFillColor(colors.HexColor("#173f5f"))
        pdf.rect(18 * mm, y, width - 36 * mm, 8 * mm, stroke=0, fill=1)
        pdf.setFillColor(colors.white)
        pdf.setFont("Helvetica-Bold", 9)
        columns = (
            (20 * mm, "Date"),
            (48 * mm, "Description"),
            (120 * mm, "Category"),
            (150 * mm, "Amount"),
            (177 * mm, "Balance"),
        )
        for x_pos, label in columns:
            pdf.drawString(x_pos, y + 2.4 * mm, label)
        return y - 6 * mm

    page_number = 1
    y = draw_header(page_number)
    pdf.setFont("Helvetica", 9)
    pdf.setFillColor(colors.black)

    for transaction in transactions:
        if y < 18 * mm:
            pdf.showPage()
            page_number += 1
            y = draw_header(page_number)
            pdf.setFont("Helvetica", 9)
            pdf.setFillColor(colors.black)

        amount = float(transaction["amount"])
        balance = float(transaction["balance"])
        pdf.drawString(20 * mm, y, datetime.fromisoformat(str(transaction["date"])).strftime("%d %b %Y"))
        pdf.drawString(48 * mm, y, str(transaction["description"])[:36])
        pdf.drawString(120 * mm, y, str(transaction["category"]))
        pdf.drawRightString(171 * mm, y, f"{amount:,.2f}")
        pdf.drawRightString(197 * mm, y, f"{balance:,.2f}")
        y -= 6 * mm

    pdf.save()


def generate_statement(year: int, month: int, transaction_count: int) -> tuple[Path, Path]:
    statement_month = f"{calendar.month_name[month]} {year}"
    slug = date(year, month, 1).strftime("sample_%b").lower()
    transactions = build_month_transactions(year, month, transaction_count)

    csv_path = OUTPUT_DIR / f"{slug}.csv"
    pdf_path = OUTPUT_DIR / f"{slug}.pdf"

    write_csv(transactions, csv_path)
    draw_pdf(transactions, pdf_path, statement_month)
    return csv_path, pdf_path


def main() -> None:
    schedule = ((2024, 1, 34), (2024, 2, 47), (2024, 3, 58))
    created_files: list[Path] = []

    for year, month, transaction_count in schedule:
        csv_path, pdf_path = generate_statement(year, month, transaction_count)
        created_files.extend((csv_path, pdf_path))

    print("Generated sample statements:")
    for path in created_files:
        print(f"- {path.name}")


if __name__ == "__main__":
    main()
