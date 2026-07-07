"""
retirement_parser.py
--------------------
Parses user-maintained EPF and NPS CSV files into RetirementSnapshot list.

EPF CSV format:
  Month, EmployeeContribution, EmployerContribution, Interest, ClosingBalance, Notes

NPS CSV format:
  Month, EmployeeContribution, EmployerContribution, VoluntaryContribution,
  ClosingBalance, Scheme, Notes

Month format: YYYY-MM-DD (first day of the month, or last day for annual entries).

Two public text functions (no file I/O, fully testable):
  - parse_epf_csv_text(text) -> list[RetirementSnapshot]
  - parse_nps_csv_text(text) -> list[RetirementSnapshot]

Two file-reading wrappers:
  - parse_epf_csv(path) -> list[RetirementSnapshot]
  - parse_nps_csv(path) -> list[RetirementSnapshot]
"""
import csv
import io
from datetime import date, datetime
from pathlib import Path

from src.models import RetirementSnapshot


def _parse_month(s: str) -> date:
    return datetime.strptime(s.strip(), "%Y-%m-%d").date()


def _float(s: str) -> float:
    return float(s.strip()) if s.strip() else 0.0


def parse_epf_csv_text(text: str) -> list:
    """Parse EPF passbook CSV text into RetirementSnapshot rows."""
    reader = csv.DictReader(io.StringIO(text.strip()))
    rows = []
    for row in reader:
        notes_raw = row.get("Notes", "").strip()
        rows.append(RetirementSnapshot(
            month=_parse_month(row["Month"]),
            account_id="EPF_MAIN",
            employee_contribution=_float(row["EmployeeContribution"]),
            employer_contribution=_float(row["EmployerContribution"]),
            interest_or_returns=_float(row["Interest"]),
            closing_balance=_float(row["ClosingBalance"]),
            notes=notes_raw or None,
        ))
    return rows


def parse_epf_csv(path: Path) -> list:
    """Read an EPF CSV file and parse into RetirementSnapshot rows."""
    return parse_epf_csv_text(path.read_text(encoding="utf-8-sig"))


def parse_nps_csv_text(text: str) -> list:
    """Parse NPS statement CSV text into RetirementSnapshot rows."""
    reader = csv.DictReader(io.StringIO(text.strip()))
    rows = []
    for row in reader:
        notes_raw = row.get("Notes", "").strip()
        # VoluntaryContribution is added to employee_contribution for simplicity
        employee = _float(row.get("EmployeeContribution", "0"))
        voluntary = _float(row.get("VoluntaryContribution", "0"))
        rows.append(RetirementSnapshot(
            month=_parse_month(row["Month"]),
            account_id="NPS_TIER1",
            employee_contribution=employee + voluntary,
            employer_contribution=_float(row.get("EmployerContribution", "0")),
            interest_or_returns=0.0,   # NPS returns captured via NAV change, not explicit interest
            closing_balance=_float(row["ClosingBalance"]),
            notes=notes_raw or None,
        ))
    return rows


def parse_nps_csv(path: Path) -> list:
    """Read an NPS CSV file and parse into RetirementSnapshot rows."""
    return parse_nps_csv_text(path.read_text(encoding="utf-8-sig"))
