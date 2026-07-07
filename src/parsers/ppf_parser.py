"""Parse user-maintained PPF CSV into RetirementSnapshot rows.

PPF CSV format:
  Date,Type,Amount,Balance

Type is Deposit or Interest. Maps to RetirementSnapshot with account_id="PPF_MAIN".
Deposits go to employee_contribution, Interest to interest_or_returns.

Public API:
  parse_ppf_csv_text(text) -> list[RetirementSnapshot]
  parse_ppf_csv(path) -> list[RetirementSnapshot]
"""
import csv
import io
from datetime import datetime
from pathlib import Path

from src.models import RetirementSnapshot


def _parse_date(s: str):
    return datetime.strptime(s.strip(), "%Y-%m-%d").date()


def _float(s: str) -> float:
    return float(s.strip()) if s.strip() else 0.0


def parse_ppf_csv_text(text: str) -> list:
    reader = csv.DictReader(io.StringIO(text.strip()))
    rows = []
    for row in reader:
        txn_type = row.get("Type", "").strip()
        amount = _float(row["Amount"])
        rows.append(RetirementSnapshot(
            month=_parse_date(row["Date"]),
            account_id="PPF_MAIN",
            employee_contribution=amount if txn_type == "Deposit" else 0.0,
            employer_contribution=0.0,
            interest_or_returns=amount if txn_type == "Interest" else 0.0,
            closing_balance=_float(row["Balance"]),
        ))
    return rows


def parse_ppf_csv(path: Path) -> list:
    return parse_ppf_csv_text(path.read_text(encoding="utf-8-sig"))
