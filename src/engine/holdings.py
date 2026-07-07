"""
holdings.py
-----------
Aggregates open lots into per-(account, security) Holding rows and marks
current value using the latest available price.

Public API:
  compute_holdings(lots, prices, securities) -> list[Holding]

Aggregation key: (account_id, security_id).
Lots with remaining_units <= 0 are skipped.
Holdings are sorted by current_value_inr descending.
"""
from collections import defaultdict

from src.models import Lot, Price, Security, Holding


def compute_holdings(
    lots: list,
    prices: list,
    securities: dict,
) -> list:
    """
    Aggregate remaining lots into Holdings marked with current market value.

    Args:
        lots:       List of Lot objects (from lot_engine.build_lots).
        prices:     List of Price objects for all securities.
        securities: Dict of security_id → Security (from config_loader).

    Returns:
        List of Holding objects sorted by current_value_inr descending.
    """
    # Latest price per security (sort by date so last write wins)
    latest_price: dict = {}
    for p in sorted(prices, key=lambda x: x.price_date):
        latest_price[p.security_id] = p.price_inr

    # Aggregate remaining units and book cost per (account_id, security_id)
    agg: dict = defaultdict(lambda: {"units": 0.0, "book_cost": 0.0})

    for lot in lots:
        if lot.remaining_units <= 0:
            continue
        key = (lot.account_id, lot.security_id)
        agg[key]["units"]     += lot.remaining_units
        agg[key]["book_cost"] += lot.remaining_units * lot.cost_per_unit_inr

    holdings = []
    for (account_id, security_id), data in agg.items():
        units     = data["units"]
        book_cost = data["book_cost"]

        price_inr     = latest_price.get(security_id, 0.0)
        current_value = units * price_inr

        sec           = securities.get(security_id)
        asset_class   = sec.asset_class   if sec else "Unknown"
        employer_stock= sec.employer_stock if sec else False
        liquidity     = sec.liquidity     if sec else "Liquid"

        holdings.append(Holding(
            account_id=account_id,
            security_id=security_id,
            current_units=round(units, 6),
            average_cost_inr=round(book_cost / units, 4) if units else 0.0,
            current_price_inr=price_inr,
            current_value_inr=round(current_value, 2),
            book_cost_inr=round(book_cost, 2),
            unrealized_gain_inr=round(current_value - book_cost, 2),
            asset_class=asset_class,
            employer_stock=employer_stock,
            liquidity_bucket=liquidity,
        ))

    return sorted(holdings, key=lambda h: -h.current_value_inr)
