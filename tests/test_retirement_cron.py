"""Tests for retirement_cron — mocks NAV fetch and Telegram send."""
from datetime import date
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from scripts.retirement_cron import (
    _append_epf_row, _should_run,
    _read_last_month, _build_message,
)


def test_should_run_within_valid_until():
    config = {"valid_until": "2027-03-31"}
    assert _should_run(config, date(2026, 7, 1)) is True


def test_should_run_past_valid_until():
    config = {"valid_until": "2026-06-30"}
    assert _should_run(config, date(2026, 7, 1)) is False


def test_append_epf_row_new_file(tmp_path):
    path = tmp_path / "epf.csv"
    config = {"monthly_employee": 10000, "monthly_employer": 10000}
    result = _append_epf_row(path, config, date(2026, 7, 1))
    assert result is not None
    assert result["closing_balance"] == 20000.0
    # Read back
    text = path.read_text()
    assert "2026-07-01" in text
    assert "10000" in text


def test_append_epf_row_existing_file(tmp_path):
    path = tmp_path / "epf.csv"
    path.write_text(
        "Month,EmployeeContribution,EmployerContribution,Interest,ClosingBalance,Notes\n"
        "2026-06-01,10000,10000,0,100000,\n"
    )
    config = {"monthly_employee": 10000, "monthly_employer": 10000}
    result = _append_epf_row(path, config, date(2026, 7, 1))
    assert result["closing_balance"] == 120000.0  # 100000 + 20000


def test_append_epf_row_dedup(tmp_path):
    path = tmp_path / "epf.csv"
    path.write_text(
        "Month,EmployeeContribution,EmployerContribution,Interest,ClosingBalance,Notes\n"
        "2026-07-01,10000,10000,0,20000,\n"
    )
    config = {"monthly_employee": 10000, "monthly_employer": 10000}
    result = _append_epf_row(path, config, date(2026, 7, 1))
    assert result is None  # already exists


def test_read_last_month_empty(tmp_path):
    path = tmp_path / "epf.csv"
    assert _read_last_month(path) is None


def test_build_message_success():
    epf = {"closing_balance": 345678.0, "contribution": 20000.0}
    nps = {"corpus": 400000.0, "contribution": 5000.0, "nav": 50.00, "units": 200.0}
    msg = _build_message(epf, nps, date(2026, 7, 1))
    assert "EPF/NPS Auto-Fill" in msg
    assert "20,000" in msg
