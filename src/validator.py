"""
validator.py
------------
Portfolio data integrity checks.

validate() returns a list of warning strings. An empty list means the
data is clean. Warnings are displayed in the Controls sheet of the workbook.

Checks performed:
  - Duplicate transaction IDs
  - Transactions referencing unknown account IDs
  - Transactions referencing unknown security IDs
  - Lots with negative remaining units (oversell)
  - Holdings with zero current price (missing price data)
  - Prices older than 7 days (stale)
"""
from datetime import date


def validate(
    transactions: list,
    lots: list,
    holdings: list,
    prices: list,
    securities: dict,
    accounts: dict,
) -> list:
    """
    Run integrity checks on portfolio data.

    Args:
        transactions: All Transaction objects.
        lots:         All Lot objects from lot_engine.
        holdings:     Holding objects from holdings engine.
        prices:       Price objects.
        securities:   Dict of security_id → Security.
        accounts:     Dict of account_id → Account.

    Returns:
        List of warning strings. Empty if data is clean.
    """
    warnings = []
    today = date.today()

    # Duplicate transaction IDs
    seen_ids: set = set()
    for t in transactions:
        if t.txn_id in seen_ids:
            warnings.append(f"Duplicate transaction ID: {t.txn_id}")
        seen_ids.add(t.txn_id)

    # Orphan account references
    for t in transactions:
        if accounts and t.account_id not in accounts:
            warnings.append(f"Unknown account ID in transaction {t.txn_id}: {t.account_id}")

    # Orphan security references
    for t in transactions:
        if securities is not None and t.security_id not in securities:
            warnings.append(f"Unknown security ID in transaction {t.txn_id}: {t.security_id}")

    # Negative remaining units (oversell bug)
    for lot in lots:
        if lot.remaining_units < -0.001:
            warnings.append(
                f"Negative remaining units in lot {lot.lot_id}: {lot.remaining_units:.4f}"
            )

    # Missing prices
    for h in holdings:
        if h.current_price_inr == 0.0:
            warnings.append(f"Missing price for security: {h.security_id}")

    # Stale prices (> 7 days)
    for p in prices:
        age = (today - p.price_date).days
        if age > 7:
            warnings.append(
                f"Stale price for {p.security_id}: {p.price_date} ({age} days old)"
            )

    return warnings
