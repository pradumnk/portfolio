import math
from datetime import date
from src.engine.history import append_snapshot, read_history


def test_append_to_new_file_creates_header_and_row(tmp_path):
    path = tmp_path / "history.csv"
    append_snapshot(path, date(2026, 6, 27), 1234567.0, 923456.0, 311111.0, 456789.0, 0.142, 0.315)
    rows = read_history(path)
    assert len(rows) == 1
    assert rows[0]["Date"] == "2026-06-27"
    assert rows[0]["NetWorth"] == "1234567.00"
    assert rows[0]["EmployerStockValue"] == "456789.00"


def test_append_to_existing_file_adds_row(tmp_path):
    path = tmp_path / "history.csv"
    append_snapshot(path, date(2026, 5, 1), 100.0, 70.0, 30.0, 20.0, 0.1, 0.2)
    append_snapshot(path, date(2026, 6, 1), 110.0, 75.0, 35.0, 22.0, 0.11, 0.22)
    rows = read_history(path)
    assert len(rows) == 2
    assert rows[0]["Date"] == "2026-05-01"
    assert rows[1]["Date"] == "2026-06-01"


def test_same_date_dedup_updates_in_place(tmp_path):
    path = tmp_path / "history.csv"
    append_snapshot(path, date(2026, 6, 1), 100.0, 70.0, 30.0, 20.0, 0.1, 0.2)
    append_snapshot(path, date(2026, 6, 1), 110.0, 75.0, 35.0, 22.0, 0.11, 0.22)
    rows = read_history(path)
    assert len(rows) == 1
    assert rows[0]["NetWorth"] == "110.00"


def test_read_history_empty_when_file_missing(tmp_path):
    rows = read_history(tmp_path / "nonexistent.csv")
    assert rows == []


def test_nan_xirr_stored_as_empty(tmp_path):
    path = tmp_path / "history.csv"
    append_snapshot(path, date(2026, 6, 1), 100.0, 70.0, 30.0, 20.0, float("nan"), 0.2)
    rows = read_history(path)
    assert rows[0]["IndiaXIRR"] == ""
    assert rows[0]["USXIRR"] == "0.200000"
