"""
benchmark_parser.py — Parse benchmark index files from data/raw/benchmarks/.

NSE TRI downloads typically have columns: Date, Open, High, Low, Close.
Supports both XLSX and CSV formats.
This parser extracts Date + Close, merges multiple files per benchmark,
deduplicates by date (latest file wins), and returns sorted results.
"""
import csv
from datetime import date, datetime
from pathlib import Path

import openpyxl

from src.models import BenchmarkPrice


def parse_benchmark(benchmark_name: str, benchmarks_dir: str) -> list[BenchmarkPrice]:
    """
    Glob {benchmarks_dir}/{benchmark_name}*.{xlsx,csv}, parse Date + Close,
    merge all files, dedup by date (latest file wins), sort chronologically.
    """
    bdir = Path(benchmarks_dir)
    files = sorted(bdir.glob(f"{benchmark_name}*.xlsx")) + sorted(bdir.glob(f"{benchmark_name}*.csv"))
    if not files:
        return []

    by_date: dict[date, BenchmarkPrice] = {}
    for f in files:
        if f.suffix == ".csv":
            rows = _read_csv(f)
        else:
            rows = _read_xlsx(f)
        for bp in _parse_rows(rows, benchmark_name):
            by_date[bp.date] = bp

    return sorted(by_date.values(), key=lambda p: p.date)


def _read_xlsx(path: Path) -> list[list]:
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws = wb.active
    rows = [list(r) for r in ws.iter_rows(values_only=True)]
    wb.close()
    return rows


def _read_csv(path: Path) -> list[list]:
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.reader(f)
        return [row for row in reader]


def _parse_rows(rows: list[list], benchmark_name: str) -> list[BenchmarkPrice]:
    if not rows:
        return []

    header = [str(h).strip().lower() if h else "" for h in rows[0]]
    date_col = _find_col(header, ("date",))
    close_col = _find_col(header, ("close", "closing index value", "index close"))

    if date_col is None or close_col is None:
        return []

    prices = []
    for row in rows[1:]:
        if len(row) <= max(date_col, close_col):
            continue
        d = _parse_date(row[date_col])
        if d is None:
            continue
        try:
            close = float(str(row[close_col]).strip())
        except (ValueError, TypeError):
            continue
        prices.append(BenchmarkPrice(date=d, close_value=close, benchmark_name=benchmark_name))

    return prices


def _find_col(header: list[str], names: tuple[str, ...]) -> int | None:
    for i, h in enumerate(header):
        if h in names:
            return i
    return None


def _parse_date(val) -> date | None:
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date) and not isinstance(val, datetime):
        return val
    if not isinstance(val, str):
        return None
    val = val.strip()
    for fmt in ("%d-%m-%Y", "%d %b %Y", "%d-%b-%Y", "%Y-%m-%d", "%d-%B-%Y"):
        try:
            return datetime.strptime(val, fmt).date()
        except ValueError:
            continue
    return None
