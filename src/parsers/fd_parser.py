"""Parse user-maintained FD CSV into FixedDeposit objects.

FD CSV format:
  FD_ID,Bank,OpenDate,MaturityDate,Principal,Rate,Compounding

Public API:
  parse_fd_csv_text(text) -> list[FixedDeposit]
  parse_fd_csv(path) -> list[FixedDeposit]
  compute_fd_current_value(fd, as_of_date) -> float
"""
import csv
import io
from datetime import date, datetime
from pathlib import Path

from src.models import FixedDeposit

_COMPOUNDING_MAP = {"Quarterly": 4, "Monthly": 12, "Annual": 1}


def _parse_date(s: str):
    return datetime.strptime(s.strip(), "%Y-%m-%d").date()


def parse_fd_csv_text(text: str) -> list:
    reader = csv.DictReader(io.StringIO(text.strip()))
    fds = []
    for row in reader:
        fds.append(FixedDeposit(
            fd_id=row["FD_ID"].strip(),
            bank=row["Bank"].strip(),
            open_date=_parse_date(row["OpenDate"]),
            maturity_date=_parse_date(row["MaturityDate"]),
            principal=float(row["Principal"].strip()),
            rate=float(row["Rate"].strip()),
            compounding=row["Compounding"].strip(),
        ))
    return fds


def parse_fd_csv(path: Path) -> list:
    return parse_fd_csv_text(path.read_text(encoding="utf-8-sig"))


def compute_fd_current_value(fd: FixedDeposit, as_of_date: date) -> float:
    """Compute current value using compound interest. Caps at maturity."""
    n = _COMPOUNDING_MAP.get(fd.compounding, 4)
    rate = fd.rate / 100.0
    # Cap elapsed time at maturity
    end = min(as_of_date, fd.maturity_date)
    days_elapsed = (end - fd.open_date).days
    total_days = (fd.maturity_date - fd.open_date).days
    if total_days <= 0 or days_elapsed <= 0:
        return fd.principal
    # Number of compounding periods elapsed
    periods = n * (days_elapsed / 365.25)
    return fd.principal * (1 + rate / n) ** periods
