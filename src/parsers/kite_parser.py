"""Parse Zerodha Kite tradebook CSV into Transaction objects.

Kite tradebook CSV format (from Console > Reports > Tradebook):
  trade_date,symbol,exchange,segment,trade_type,quantity,price,order_id

Corporate actions CSV format (user-maintained):
  Date,Symbol,Action,Ratio

Public API:
  parse_kite_csv_text(text, account_id, fx_rate) -> list[Transaction]
  parse_kite_csv(path, account_id, fx_rate) -> list[Transaction]
  parse_corporate_actions_text(text) -> list[dict]
  parse_corporate_actions_csv(path) -> list[dict]
  apply_corporate_actions(lots, actions) -> None
  discover_securities(transactions) -> dict[str, Security]
"""
import csv
import io
import hashlib
from datetime import datetime
from pathlib import Path

from src.models import Transaction, Lot, Security

# Symbols renamed on exchange — map old → current
SYMBOL_RENAMES = {
    "ZOMATO": "ETERNAL",
    "BARBEQUE": "UFBL",
    "VISAGAR": "VIVIDHA",
}


def _parse_date(s: str):
    return datetime.strptime(s.strip(), "%Y-%m-%d").date()


def _txn_id(trade_id: str, symbol: str, trade_type: str) -> str:
    raw = f"KITE_{trade_id}_{symbol}_{trade_type}"
    return "K" + hashlib.md5(raw.encode()).hexdigest()[:10].upper()


def parse_kite_csv_text(text: str, account_id: str, fx_rate: float) -> list:
    reader = csv.DictReader(io.StringIO(text.strip()))
    txns = []
    for row in reader:
        symbol = SYMBOL_RENAMES.get(row["symbol"].strip(), row["symbol"].strip())
        trade_type = row["trade_type"].strip().lower()
        quantity = float(row["quantity"].strip())
        price = float(row["price"].strip())
        gross = quantity * price

        is_buy = trade_type == "buy"
        txn_type = "StockBuy" if is_buy else "StockSell"
        units = quantity if is_buy else -quantity
        amount = -gross if is_buy else gross  # outflow negative, inflow positive

        txns.append(Transaction(
            txn_id=_txn_id(row.get("trade_id", row.get("order_id", "")), symbol, trade_type),
            txn_date=_parse_date(row["trade_date"]),
            account_id=account_id,
            security_id=symbol,
            txn_type=txn_type,
            units=units,
            price_per_unit=price,
            gross_amount=amount,
            fees=0.0,
            taxes=0.0,
            net_amount=amount,
            currency="INR",
            fx_rate_inr=fx_rate,
            net_amount_inr=amount * fx_rate,
            source_file="kite_tradebook",
        ))
    return txns


def parse_kite_csv(path: Path, account_id: str, fx_rate: float = 1.0) -> list:
    return parse_kite_csv_text(path.read_text(encoding="utf-8-sig"), account_id, fx_rate)


def parse_corporate_actions_text(text: str) -> list:
    reader = csv.DictReader(io.StringIO(text.strip()))
    actions = []
    for row in reader:
        ratio_parts = row["Ratio"].strip().split(":")
        actions.append({
            "date": _parse_date(row["Date"]),
            "symbol": row["Symbol"].strip(),
            "action": row["Action"].strip(),
            "ratio_from": int(ratio_parts[0]),
            "ratio_to": int(ratio_parts[1]),
        })
    return sorted(actions, key=lambda a: a["date"])


def parse_corporate_actions_csv(path: Path) -> list:
    return parse_corporate_actions_text(path.read_text(encoding="utf-8-sig"))


def apply_corporate_actions(lots: list, actions: list) -> None:
    """Mutate lots in place to reflect splits and bonuses.

    For Split ratio_from:ratio_to (e.g., 1:5):
      units *= ratio_to / ratio_from
      cost_per_unit /= ratio_to / ratio_from

    For Bonus ratio_from:ratio_to (e.g., 1:1):
      new_total = units + units * (ratio_to / ratio_from)
      cost_per_unit = total_cost / new_total
    """
    for action in sorted(actions, key=lambda a: a["date"]):
        for lot in lots:
            if lot.security_id != action["symbol"]:
                continue
            if lot.open_date > action["date"]:
                continue  # lot opened after action — not affected

            multiplier = action["ratio_to"] / action["ratio_from"]

            if action["action"] == "Split":
                lot.open_units = round(lot.open_units * multiplier, 6)
                lot.remaining_units = round(lot.remaining_units * multiplier, 6)
                lot.cost_per_unit_inr = round(lot.open_cost_inr / lot.open_units, 6)

            elif action["action"] == "Bonus":
                new_total = lot.open_units + lot.open_units * multiplier
                remaining_ratio = lot.remaining_units / lot.open_units if lot.open_units else 0
                lot.open_units = round(new_total, 6)
                lot.remaining_units = round(new_total * remaining_ratio, 6)
                lot.cost_per_unit_inr = round(lot.open_cost_inr / lot.open_units, 6)


def discover_securities(transactions: list) -> dict:
    """Auto-create Security entries for unique stock symbols."""
    seen = {}
    for txn in transactions:
        if txn.txn_type in ("StockBuy", "StockSell") and txn.security_id not in seen:
            seen[txn.security_id] = Security(
                id=txn.security_id,
                name=txn.security_id,
                type="DirectEquity",
                asset_class="DirectEquity",
                sub_asset_class="",
                geography="IN",
                employer_stock=False,
                liquidity="Liquid",
            )
    return seen
