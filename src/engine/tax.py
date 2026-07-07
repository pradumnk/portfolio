"""
tax.py
------
Classifies open lots as STCG or LTCG based on holding period and asset class.

Thresholds (from settings.tax_rules):
  IndiaEquity              → equity_stcg_months    (default 12)
  USEquity / EmployerStock → us_equity_stcg_months (default 24)
  Debt                     → always STCG at slab rate (Finance Act 2023, Sec 50AA)
                             No LTCG benefit for debt MFs regardless of holding period or purchase date.

Indian tax rules for foreign equity (post-Budget 2024, effective 23-Jul-2024):
  LTCG (>24 months): 12.5% flat, no indexation  (Sec 112)
  STCG (≤24 months): added to income, slab rate (assume 30%)

A lot held for >= threshold months is LTCG; otherwise STCG.
Lots with remaining_units <= 0 are skipped.

Public API:
  classify_lots(lots, securities, as_of_date, settings) -> list[dict]
"""
from datetime import date

from dateutil.relativedelta import relativedelta

from src.models import Lot, Security

_INDIA_EQUITY_CLASSES  = {"IndiaEquity", "Gold"}
_US_EQUITY_CLASSES     = {"USEquity", "EmployerStock"}


def classify_lots(
    lots: list,
    securities: dict,
    as_of_date: date,
    settings: dict,
) -> list:
    """
    Classify each open lot as STCG or LTCG.

    Args:
        lots:        List of Lot objects.
        securities:  Dict of security_id → Security.
        as_of_date:  Date to compute holding period against.
        settings:    Raw settings dict containing 'tax_rules'.

    Returns:
        List of dicts, one per open lot, with keys:
          lot_id, security_id, open_date, remaining_units,
          cost_per_unit_inr, book_cost_inr, holding_months,
          tax_category, asset_class.
    """
    tax_rules      = settings.get("tax_rules", {})
    equity_months  = tax_rules.get("equity_stcg_months",    12)
    us_eq_months   = tax_rules.get("us_equity_stcg_months", 24)

    result = []
    for lot in lots:
        if lot.remaining_units <= 0:
            continue

        sec         = securities.get(lot.security_id)
        asset_class = sec.asset_class if sec else lot.asset_class

        hold_start     = lot.holding_period_start or lot.open_date
        delta          = relativedelta(as_of_date, hold_start)
        holding_months = delta.years * 12 + delta.months

        if asset_class == "Debt":
            # Finance Act 2023 (Sec 50AA): all debt MF gains are STCG at slab rate,
            # regardless of holding period or purchase date.
            tax_category = "STCG"
        elif asset_class in _US_EQUITY_CLASSES:
            tax_category = "LTCG" if holding_months >= us_eq_months else "STCG"
        elif asset_class in _INDIA_EQUITY_CLASSES:
            tax_category = "LTCG" if holding_months >= equity_months else "STCG"
        else:
            # DirectEquity, RetirementEquity, etc. — default to equity rules
            tax_category = "LTCG" if holding_months >= equity_months else "STCG"

        result.append({
            "lot_id":            lot.lot_id,
            "security_id":       lot.security_id,
            "open_date":         lot.open_date,
            "remaining_units":   lot.remaining_units,
            "cost_per_unit_inr": lot.cost_per_unit_inr,
            "book_cost_inr":     lot.remaining_units * lot.cost_per_unit_inr,
            "holding_months":    holding_months,
            "tax_category":      tax_category,
            "asset_class":       asset_class,
        })

    return result
