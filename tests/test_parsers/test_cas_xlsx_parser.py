"""
Tests for cas_xlsx_parser.
Uses in-memory openpyxl workbooks written to tempfiles — no real financial data.
"""
import io
import tempfile
from datetime import date
from pathlib import Path

import openpyxl
import pytest

from src.parsers.cas_xlsx_parser import parse_cas_xlsx
from src.models import Security


# ── Fixtures ─────────────────────────────────────────────────────────────────

def _sec(sec_id, name, asset_class="IndiaEquity"):
    return Security(
        id=sec_id, name=name, type="MutualFund",
        asset_class=asset_class, sub_asset_class="",
        geography="IN", employer_stock=False, liquidity="Liquid",
    )


SECURITIES = {
    "FUND_A": _sec("FUND_A", "Tata Small Cap Fund - Direct Plan - Growth"),
    "FUND_B": _sec("FUND_B", "HDFC Short Term Debt Fund - Direct Plan", "Debt"),
}


def _make_xlsx(data_rows: list) -> Path:
    """Build a minimal MFCentral-format XLSX and return path to a tempfile."""
    wb = openpyxl.Workbook()
    ws = wb.create_sheet("Transaction Details")
    wb.remove(wb.active)  # remove default Sheet

    # Rows 1-8: metadata + blank rows matching real MFCentral layout
    ws.append(["Name",          "Test User"])
    ws.append(["Mobile Number", "+910000000000"])
    ws.append(["Email",         "test@test.com"])
    ws.append(["PAN",           "AAAAA0000A"])
    ws.append([" ", " "])
    ws.append(["From Date",     "01-Apr-2023"])
    ws.append(["To Date",       "24-Jun-2026"])
    ws.append([None])
    # Row 9: column header
    ws.append(["Scheme Name", "Transaction Description", "Date", "NAV", "Units", "Amount"])
    # Data rows
    for row in data_rows:
        ws.append(row)

    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)

    tmp = tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False)
    tmp.write(buf.read())
    tmp.close()
    return Path(tmp.name)


# ── Tests ─────────────────────────────────────────────────────────────────────

def test_sip_parsed_correctly():
    path = _make_xlsx([[
        "Tata Small Cap Fund - Direct Plan - Growth",
        "SIP Purchase-BSE - Instalment No - 1 Online",
        "15-APR-2024", "95.5234", "52.341", "4999.75",
    ]])
    txns = parse_cas_xlsx(path, "ACC1", SECURITIES)
    assert len(txns) == 1
    t = txns[0]
    assert t.txn_type == "SIP"
    assert t.security_id == "FUND_A"
    assert t.txn_date == date(2024, 4, 15)


def test_buy_sign_convention():
    """Purchase: units positive, net_amount negative (outflow)."""
    path = _make_xlsx([[
        "Tata Small Cap Fund - Direct Plan - Growth",
        "Purchase-BSE - Online", "01-JAN-2024", "90.0", "55.5", "4999.0",
    ]])
    txns = parse_cas_xlsx(path, "ACC1", SECURITIES)
    t = txns[0]
    assert t.units > 0
    assert t.net_amount < 0
    assert t.net_amount_inr < 0


def test_redemption_sign_convention():
    """Redemption: units negative, net_amount positive (inflow)."""
    path = _make_xlsx([[
        "HDFC Short Term Debt Fund - Direct Plan",
        "Redemption - ELECTRONIC PAYMENT",
        "13-MAR-2025", "31.9827", "-3126.690", "-100000.00",
    ]])
    txns = parse_cas_xlsx(path, "ACC1", SECURITIES)
    t = txns[0]
    assert t.txn_type == "Sell"
    assert t.units < 0
    assert t.net_amount > 0


def test_zero_amount_noise_rows_skipped():
    path = _make_xlsx([
        ["Tata Small Cap Fund - Direct Plan - Growth",
         "Address Updated from KRA Data", "14-NOV-2023", "0", "0", "0"],
        ["Tata Small Cap Fund - Direct Plan - Growth",
         " Cancelled", "23-SEP-2024", "0", "0", "0"],
        ["Tata Small Cap Fund - Direct Plan - Growth",
         "SIP Purchase-BSE - Instalment No - 1 Online",
         "15-APR-2024", "95.52", "52.341", "4999.75"],
    ])
    txns = parse_cas_xlsx(path, "ACC1", SECURITIES)
    assert len(txns) == 1


def test_unknown_scheme_silently_skipped():
    path = _make_xlsx([[
        "Unknown Fund Not Configured Anywhere",
        "Purchase", "01-JAN-2024", "100.0", "10.0", "1000.0",
    ]])
    txns = parse_cas_xlsx(path, "ACC1", SECURITIES)
    assert txns == []


def test_txn_id_prefixed_with_x():
    """XLSX txn IDs start with 'X' — never collides with PDF 'T' prefix."""
    path = _make_xlsx([[
        "Tata Small Cap Fund - Direct Plan - Growth",
        "Purchase", "01-JAN-2024", "90.0", "55.555", "5000.0",
    ]])
    txns = parse_cas_xlsx(path, "ACC1", SECURITIES)
    assert txns[0].txn_id.startswith("X")


def test_nav_stored_as_price_per_unit():
    path = _make_xlsx([[
        "Tata Small Cap Fund - Direct Plan - Growth",
        "SIP Purchase-BSE", "01-JAN-2024", "95.5234", "52.341", "4999.75",
    ]])
    txns = parse_cas_xlsx(path, "ACC1", SECURITIES)
    assert abs(txns[0].price_per_unit - 95.5234) < 1e-4


def test_currency_is_inr_with_unit_fx():
    path = _make_xlsx([[
        "Tata Small Cap Fund - Direct Plan - Growth",
        "Purchase", "01-JAN-2024", "90.0", "55.5", "5000.0",
    ]])
    txns = parse_cas_xlsx(path, "ACC1", SECURITIES)
    assert txns[0].currency == "INR"
    assert txns[0].fx_rate_inr == 1.0


def test_buy_type_inferred_from_purchase_description():
    path = _make_xlsx([[
        "Tata Small Cap Fund - Direct Plan - Growth",
        "Purchase-BSE - Online", "01-JAN-2024", "90.0", "55.5", "4999.0",
    ]])
    txns = parse_cas_xlsx(path, "ACC1", SECURITIES)
    assert txns[0].txn_type == "Buy"


def test_source_file_set_to_filename():
    path = _make_xlsx([[
        "Tata Small Cap Fund - Direct Plan - Growth",
        "Purchase", "01-JAN-2024", "90.0", "55.5", "5000.0",
    ]])
    txns = parse_cas_xlsx(path, "ACC1", SECURITIES)
    assert txns[0].source_file == path.name


def test_multiple_schemes_in_one_file():
    path = _make_xlsx([
        ["Tata Small Cap Fund - Direct Plan - Growth",
         "SIP Purchase-BSE", "01-FEB-2024", "90.0", "55.5", "4999.0"],
        ["HDFC Short Term Debt Fund - Direct Plan",
         "SIP Purchase-BSE", "01-FEB-2024", "30.5", "163.9", "4999.0"],
    ])
    txns = parse_cas_xlsx(path, "ACC1", SECURITIES)
    assert len(txns) == 2
    sec_ids = {t.security_id for t in txns}
    assert sec_ids == {"FUND_A", "FUND_B"}


def test_empty_workbook_returns_empty_list():
    path = _make_xlsx([])
    txns = parse_cas_xlsx(path, "ACC1", SECURITIES)
    assert txns == []
