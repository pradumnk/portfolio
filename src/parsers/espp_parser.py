"""
espp_parser.py
--------------
Parses the manually-maintained ESPP CSV (broker format) into Transactions.

CSV format (one row per ESPP purchase event):
  PurchaseDate, Shares, PurchasePrice_USD, PurchaseFMV_USD, OfferingFMV_USD, Notes

Fields:
  PurchaseDate      YYYY-MM-DD — ESPP purchase/settlement date
  Shares            Number of shares purchased (required)
  PurchasePrice_USD Discounted price actually paid per share (required)
                    → This is your cost basis per share
  PurchaseFMV_USD   Market price on the purchase date (Acquisition FMV from statement)
                    → Used to calculate the ESPP discount benefit (perquisite income)
  OfferingFMV_USD   Market price on the offering start date (Subscription FMV)
                    → Informational; used to verify 15% discount calculation
  Notes             Free text, ignored by parser

One ESPPPurchase Transaction is created per row.
Cost basis = Shares × PurchasePrice_USD × fx_rate_inr.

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


def _make_txn_id(account_id: str, purchase_date: date, shares: float, price: float) -> str:
    raw = f"{account_id}|{purchase_date}|{shares:.4f}|{price:.4f}"
    return "T" + hashlib.md5(raw.encode()).hexdigest()[:12].upper()


def parse_espp_csv_text(
    csv_text: str,
    account_id: str,
    security_id: str,
    fx: dict,
) -> list:
    """
    Parse ESPP manual CSV text into Transactions.

    Args:
        csv_text:    Raw CSV content as a string.
        account_id:  e.g. "ESPP_BROKER_01"
        security_id: e.g. "EMPLOYER_STOCK"
        fx:          Dict mapping dates to USD/INR exchange rates.

    Returns:
        List of Transaction objects (one ESPPPurchase per row).
    """
    transactions = []
    reader = csv.DictReader(io.StringIO(csv_text))

    for row in reader:
        date_str = row.get("PurchaseDate", "").strip()
        if not date_str:
            continue

        purchase_date  = _parse_date(date_str)
        shares         = float(row.get("Shares",            "").strip() or 0)
        purchase_price = float(row.get("PurchasePrice_USD", "").strip() or 0)

        if shares <= 0 or purchase_price <= 0:
            continue

        fx_rate    = _resolve_fx(purchase_date, fx)
        gross_usd  = shares * purchase_price
        net_amount = -gross_usd                     # outflow — cash paid
        net_amount_inr = net_amount * fx_rate

        txn_id = _make_txn_id(account_id, purchase_date, shares, purchase_price)

        transactions.append(Transaction(
            txn_id=txn_id,
            txn_date=purchase_date,
            account_id=account_id,
            security_id=security_id,
            txn_type="ESPPPurchase",
            units=shares,
            price_per_unit=purchase_price,
            gross_amount=net_amount,
            fees=0.0,
            taxes=0.0,
            net_amount=net_amount,
            currency="USD",
            fx_rate_inr=fx_rate,
            net_amount_inr=net_amount_inr,
            source_file="espp_manual.csv",
            comments=row.get("Notes", "").strip() or None,
        ))

    return transactions


def parse_espp_csv(
    csv_path: Path,
    account_id: str,
    security_id: str,
    fx: dict,
) -> list:
    """Read the ESPP manual CSV file and parse into Transactions."""
    text = csv_path.read_text(encoding="utf-8-sig")
    return parse_espp_csv_text(text, account_id, security_id, fx)
