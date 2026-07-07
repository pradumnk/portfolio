"""
lot_engine.py
-------------
Builds and maintains FIFO cost-basis lots from a transaction list.

Rules:
  - Buy-side types (SIP, Buy, RSUVest, ESPPPurchase, SwitchIn) open a new Lot.
  - Sell-side types (Sell, RSUSell, ESPPSell, SwitchOut) reduce lots FIFO
    within the same (account_id, security_id) bucket.
  - Lots are isolated per (account_id, security_id) — sells in one account
    never reduce lots in another.
  - Transactions are processed in date order regardless of input order.

Public API:
  build_lots(transactions) -> list[Lot]
"""
import hashlib
from collections import defaultdict

from src.models import Transaction, Lot

_BUY_TYPES = {
    "Buy", "SIP", "SwitchIn",
    "RSUVest", "ESPPPurchase",
    "EmployeeContribution", "EmployerContribution",
    "StockBuy", "PPFDeposit",
}

_SELL_TYPES = {
    "Sell", "SwitchOut",
    "RSUSell", "ESPPSell",
    "StockSell",
}


def _lot_id(txn_id: str) -> str:
    return "L" + hashlib.md5(txn_id.encode()).hexdigest()[:10].upper()


def build_lots(transactions: list) -> list:
    """
    Process transactions in chronological order, open lots for buys/vests,
    and reduce them FIFO for sells.

    Args:
        transactions: List of Transaction objects (any order).

    Returns:
        List of Lot objects reflecting remaining units after all sells.
    """
    sorted_txns = sorted(transactions, key=lambda t: t.txn_date)

    # Open lots per (account_id, security_id), preserved in insertion order
    lots_by_key: dict = defaultdict(list)
    all_lots: list = []

    for txn in sorted_txns:
        key = (txn.account_id, txn.security_id)

        if txn.txn_type in _BUY_TYPES and txn.units > 0:
            cost_inr = abs(txn.net_amount_inr)
            lot = Lot(
                lot_id=_lot_id(txn.txn_id),
                account_id=txn.account_id,
                security_id=txn.security_id,
                open_txn_id=txn.txn_id,
                open_date=txn.txn_date,
                open_units=txn.units,
                remaining_units=txn.units,
                open_cost_inr=cost_inr,
                cost_per_unit_inr=cost_inr / txn.units,
                lot_type=txn.txn_type,
                asset_class="",   # enriched by caller using securities config
                holding_period_start=txn.txn_date,
                vested_flag=(txn.txn_type == "RSUVest"),
            )
            lots_by_key[key].append(lot)
            all_lots.append(lot)

        elif txn.txn_type in _SELL_TYPES and txn.units < 0:
            units_to_reduce = abs(txn.units)
            for lot in lots_by_key[key]:
                if lot.remaining_units <= 0 or units_to_reduce <= 0:
                    continue
                deduct = min(lot.remaining_units, units_to_reduce)
                lot.remaining_units = round(lot.remaining_units - deduct, 6)
                units_to_reduce = round(units_to_reduce - deduct, 6)

    return all_lots
