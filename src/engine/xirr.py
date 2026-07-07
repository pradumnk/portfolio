"""
xirr.py
-------
Computes XIRR (Extended Internal Rate of Return) — the annualised discount
rate that makes the Net Present Value of a series of dated cashflows equal zero.

Uses scipy.optimize.brentq (bracketed root-finding) which is robust and does
not need an initial guess.

Public API:
  compute_xirr(cashflows) -> float

cashflows: list of (date, float) tuples.
  - Outflows (investments) should be negative.
  - Inflows (redemptions / current value) should be positive.

Returns:
  - Annualised rate as a decimal (0.15 = 15%).
  - 0.0  if cashflows list is empty.
  - nan  if IRR cannot be computed (e.g. all positive or all negative amounts).
"""
import math
from datetime import date

from scipy.optimize import brentq


def compute_xirr(cashflows: list) -> float:
    """
    Compute annualised XIRR for the given cashflow series.

    Args:
        cashflows: List of (date, amount) tuples. Outflows negative, inflows positive.

    Returns:
        Annualised rate as a decimal. Returns 0.0 for empty input, nan if unsolvable.
    """
    if not cashflows:
        return 0.0

    amounts = [a for _, a in cashflows]
    has_negative = any(a < 0 for a in amounts)
    has_positive = any(a > 0 for a in amounts)
    if not (has_negative and has_positive):
        return float("nan")

    # Use the earliest date as time-zero reference
    t0 = min(d for d, _ in cashflows)

    def npv(rate: float) -> float:
        return sum(
            a / (1.0 + rate) ** ((d - t0).days / 365.25)
            for d, a in cashflows
        )

    try:
        return brentq(npv, -0.9999, 100.0, maxiter=1000, xtol=1e-8)
    except (ValueError, RuntimeError):
        return float("nan")
