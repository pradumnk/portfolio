"""
history.py — Append-only net worth history log.

Public API:
  append_snapshot(history_path, snap_date, net_worth, investable, retirement,
                  employer_stock_value, india_xirr, us_xirr)
  read_history(history_path) -> list[dict]
"""
import csv
import math
from datetime import date
from pathlib import Path

_HEADER = ["Date", "NetWorth", "Investable", "Retirement",
           "EmployerStockValue", "IndiaXIRR", "USXIRR"]


def append_snapshot(history_path: Path, snap_date: date, net_worth: float,
                    investable: float, retirement: float,
                    employer_stock_value: float, india_xirr: float,
                    us_xirr: float):
    """Append one row to history CSV. Dedup: update in place if date exists."""
    rows = _read_rows(history_path)
    date_str = snap_date.isoformat()
    new_row = {
        "Date": date_str,
        "NetWorth": f"{net_worth:.2f}",
        "Investable": f"{investable:.2f}",
        "Retirement": f"{retirement:.2f}",
        "EmployerStockValue": f"{employer_stock_value:.2f}",
        "IndiaXIRR": "" if math.isnan(india_xirr) else f"{india_xirr:.6f}",
        "USXIRR": "" if math.isnan(us_xirr) else f"{us_xirr:.6f}",
    }
    updated = False
    for i, row in enumerate(rows):
        if row["Date"] == date_str:
            rows[i] = new_row
            updated = True
            break
    if not updated:
        rows.append(new_row)
    _write_rows(history_path, rows)


def read_history(history_path: Path) -> list[dict]:
    """Read all history rows. Returns empty list if file doesn't exist."""
    return _read_rows(history_path)


def _read_rows(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def _write_rows(path: Path, rows: list[dict]):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=_HEADER)
        writer.writeheader()
        writer.writerows(rows)
