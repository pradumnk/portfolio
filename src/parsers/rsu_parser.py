"""
rsu_parser.py
-------------
Parses the manually-maintained RSU CSV (broker format) into Transactions.

CSV format (one row per vest event):
  VestDate, AwardID, AwardDate, GrossShares, WithheldShares, NetShares, FMV_USD, Notes

Fields:
  VestDate        YYYY-MM-DD — date shares were delivered to your account
  AwardID         broker award identifier (from "Restricted Stock Activity" PDF)
  AwardDate       YYYY-MM-DD — original grant date (optional, leave blank if unknown)
  GrossShares     Total shares vested before tax withholding (optional if unknown)
  WithheldShares  Shares sold to cover taxes (optional if unknown)
  NetShares       Shares actually delivered — what lands in your portfolio (required)
  FMV_USD         Fair market value per share at vest date in USD (required)
  Notes           Free text, ignored by parser

One RSUVest Transaction is created per row using NetShares and FMV_USD.
Cost basis = NetShares × FMV_USD × fx_rate_inr (perquisite tax already paid).

FX rates dict: {date → float}. Nearest earlier date used if exact date missing.
"""
import csv
import hashlib
import io
from datetime import date, datetime
from pathlib import Path

from src.models import Transaction

_FX_FALLBACK_RATE = 84.0


def _parse_date(s: str) -> date:
    s = s.strip()
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%d-%b-%Y"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue
    raise ValueError(f"Cannot parse date: {s!r}")


def _resolve_fx(txn_date: date, fx: dict) -> float:
    if not fx:
        return _FX_FALLBACK_RATE
    if txn_date in fx:
        return fx[txn_date]
    earlier = [d for d in fx if d <= txn_date]
    if earlier:
        return fx[max(earlier)]
    later = [d for d in fx if d > txn_date]
    if later:
        return fx[min(later)]
    return _FX_FALLBACK_RATE


def _make_txn_id(account_id: str, vest_date: date, award_id: str, units: float) -> str:
    raw = f"{account_id}|{vest_date}|{award_id}|{units:.4f}"
    return "T" + hashlib.md5(raw.encode()).hexdigest()[:12].upper()


def parse_rsu_csv_text(
    csv_text: str,
    account_id: str,
    security_id: str,
    fx: dict,
) -> list:
    """
    Parse RSU manual CSV text into Transactions.

    Args:
        csv_text:    Raw CSV content as a string.
        account_id:  e.g. "RSU_BROKER_01"
        security_id: e.g. "EMPLOYER_STOCK"
        fx:          Dict mapping dates to USD/INR exchange rates.

    Returns:
        List of Transaction objects (one RSUVest per row).
    """
    transactions = []
    reader = csv.DictReader(io.StringIO(csv_text))

    for row in reader:
        vest_date_str = row.get("VestDate", "").strip()
        if not vest_date_str:
            continue

        vest_date  = _parse_date(vest_date_str)
        net_shares = float(row.get("NetShares", "").strip() or 0)
        fmv_usd    = float(row.get("FMV_USD",   "").strip() or 0)
        award_id   = row.get("AwardID", "").strip() or "unknown"

        if net_shares <= 0 or fmv_usd <= 0:
            continue

        fx_rate        = _resolve_fx(vest_date, fx)
        gross_usd      = net_shares * fmv_usd
        net_amount_inr = -(gross_usd * fx_rate)   # outflow (cost basis event)

        # Optional fields for lot metadata
        award_date_str = row.get("AwardDate", "").strip()
        award_date     = _parse_date(award_date_str) if award_date_str else None

        txn_id = _make_txn_id(account_id, vest_date, award_id, net_shares)

        transactions.append(Transaction(
            txn_id=txn_id,
            txn_date=vest_date,
            account_id=account_id,
            security_id=security_id,
            txn_type="RSUVest",
            units=net_shares,
            price_per_unit=fmv_usd,
            gross_amount=-gross_usd,
            fees=0.0,
            taxes=0.0,
            net_amount=-gross_usd,
            currency="USD",
            fx_rate_inr=fx_rate,
            net_amount_inr=net_amount_inr,
            source_file="rsu_manual.csv",
            lot_reference=award_id,
            comments=row.get("Notes", "").strip() or None,
        ))

    return transactions


def parse_rsu_csv(
    csv_path: Path,
    account_id: str,
    security_id: str,
    fx: dict,
) -> list:
    """Read the RSU manual CSV file and parse into Transactions."""
    text = csv_path.read_text(encoding="utf-8-sig")
    return parse_rsu_csv_text(text, account_id, security_id, fx)
