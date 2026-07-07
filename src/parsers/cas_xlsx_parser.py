"""
cas_xlsx_parser.py
------------------
Parses MFCentral CAS XLSX (Detailed Report) into Transaction list.

Sheet structure (MFCentral format):
  "Transaction Details" sheet
  Rows 1-4 : investor info (Name, Mobile, Email, PAN)
  Row 5    : blank
  Rows 6-7 : date range (From Date / To Date)
  Row 8    : blank
  Row 9    : header — Scheme Name | Transaction Description | Date | NAV | Units | Amount
  Row 10+  : data rows

Sign convention in XLSX:
  Amount: positive = outflow (purchase), negative = inflow (redemption)
  Units:  positive = arriving (purchase), negative = leaving (redemption)

Normalised to system convention on output:
  net_amount: negative = outflow (purchase), positive = inflow (redemption)
  units:      positive = buy, negative = sell

txn_id prefix is "X" (vs "T" for PDF) to guarantee no cross-format collisions.

Public API:
  parse_cas_xlsx(xlsx_path, account_id, securities) -> list[Transaction]
"""
import hashlib
from datetime import datetime, date
from pathlib import Path
from typing import Optional

from src.models import Transaction, Security


_HEADER_MARKER = "Scheme Name"

_TXN_TYPE_MAP = {
    "sip purchase":  "SIP",
    "purchase":      "Buy",
    "switch in":     "SwitchIn",
    "switch out":    "SwitchOut",
    "redemption":    "Sell",
    "dividend":      "Dividend",
    "reinvestment":  "Dividend",
}


def _infer_txn_type(description: str) -> str:
    desc = description.lower().strip()
    for key, val in _TXN_TYPE_MAP.items():
        if key in desc:
            return val
    return "Buy"


def _parse_date(s: str) -> Optional[date]:
    # Python strptime %b/%B are case-insensitive — no need to mangle the format
    for fmt in ("%d-%b-%Y", "%d-%B-%Y", "%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(s.strip(), fmt).date()
        except ValueError:
            continue
    return None


def _to_float(v) -> float:
    if v is None:
        return 0.0
    try:
        return float(v)
    except (ValueError, TypeError):
        return float(str(v).replace(",", "").strip() or "0")


def _make_txn_id(account_id: str, txn_date: date, security_id: str,
                 net_amount: float, units: float) -> str:
    raw = f"{account_id}|{txn_date}|{security_id}|{net_amount:.4f}|{units:.6f}"
    return "X" + hashlib.md5(raw.encode()).hexdigest()[:12].upper()


def _match_security(scheme_name: str, securities: dict) -> Optional[str]:
    """Match scheme name to security_id by substring — same logic as cas_parser."""
    name = " ".join(scheme_name.lower().split())
    for sec_id, sec in securities.items():
        sec_name = " ".join(sec.name.lower().split())
        if sec_name in name or name in sec_name:
            return sec_id
    return None


def parse_cas_xlsx(
    xlsx_path: Path,
    account_id: str,
    securities: dict,
) -> list:
    """
    Parse a MFCentral CAS XLSX file into a list of Transaction objects.
    Requires openpyxl — install with: pip install openpyxl

    Rows where Amount == 0 or Units == 0 are skipped (noise: address updates,
    SIP cancellations, bank mandate changes).
    Schemes not present in securities dict are silently skipped.
    """
    try:
        import openpyxl
    except ImportError:
        raise ImportError(
            "openpyxl is not installed. Run: pip install openpyxl"
        )

    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        wb = openpyxl.load_workbook(xlsx_path, data_only=True)
    ws = wb["Transaction Details"] if "Transaction Details" in wb.sheetnames else wb.active

    transactions: list = []
    in_data = False

    for row in ws.iter_rows(values_only=True):
        # Wait for the header row before processing data
        if not in_data:
            if row[0] is not None and str(row[0]).strip() == _HEADER_MARKER:
                in_data = True
            continue

        # Unpack the six columns
        if len(row) < 6:
            continue
        scheme_raw, desc_raw, date_raw, nav_raw, units_raw, amount_raw = row[:6]

        if not scheme_raw or str(scheme_raw).strip() in ("", " "):
            continue

        amount_val = _to_float(amount_raw)
        units_val  = _to_float(units_raw)

        # Skip noise rows: address updates, cancellations, bank mandate changes
        if abs(amount_val) < 1e-6 or abs(units_val) < 1e-6:
            continue

        security_id = _match_security(str(scheme_raw), securities)
        if security_id is None:
            continue

        txn_date = _parse_date(str(date_raw)) if date_raw else None
        if txn_date is None:
            continue

        nav      = _to_float(nav_raw)
        txn_type = _infer_txn_type(str(desc_raw or ""))

        # Normalise to system sign convention
        if txn_type in ("Sell", "SwitchOut"):
            net_amount = abs(amount_val)   # inflow  → positive
            units      = -abs(units_val)   # leaving → negative
        else:
            net_amount = -abs(amount_val)  # outflow → negative
            units      = abs(units_val)    # arriving → positive

        txn_id = _make_txn_id(account_id, txn_date, security_id, net_amount, units)

        transactions.append(Transaction(
            txn_id=txn_id,
            txn_date=txn_date,
            account_id=account_id,
            security_id=security_id,
            txn_type=txn_type,
            units=units,
            price_per_unit=nav,
            gross_amount=net_amount,
            fees=0.0,
            taxes=0.0,
            net_amount=net_amount,
            currency="INR",
            fx_rate_inr=1.0,
            net_amount_inr=net_amount,
            source_file=str(xlsx_path.name),
        ))

    return transactions
