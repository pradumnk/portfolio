"""
allocation.py
-------------
Computes current vs target asset allocation and flags drift.

Retirement accounts (EPF, NPS) are included in the total portfolio value
using the latest closing balance from RetirementSnapshot rows.

EPF → RetirementDebt
NPS → RetirementEquity

Public API:
  compute_allocation(holdings, retirement_snapshots, settings) -> list[AllocationRow]
"""
from collections import defaultdict

from src.models import Holding, RetirementSnapshot, AllocationRow

_REBALANCE_THRESHOLD = 0.05   # flag if drift > 5 percentage points


def compute_allocation(
    holdings: list,
    retirement_snapshots: list,
    settings: dict,
) -> list:
    """
    Compute allocation rows showing current vs target weights per asset class.

    Args:
        holdings:             List of Holding objects (from holdings engine).
        retirement_snapshots: List of RetirementSnapshot rows (EPF / NPS).
        settings:             Raw settings dict containing 'target_allocation'.

    Returns:
        List of AllocationRow objects sorted by asset class name.
        Returns empty list if total portfolio value is zero.
    """
    target = settings.get("target_allocation", {})

    values: dict = defaultdict(float)

    for h in holdings:
        values[h.asset_class] += h.current_value_inr

    # Latest closing balance per retirement account
    latest_ret: dict = {}
    for snap in sorted(retirement_snapshots, key=lambda s: s.month):
        latest_ret[snap.account_id] = snap.closing_balance

    values["RetirementDebt"]   += latest_ret.get("EPF_MAIN", 0.0)
    values["RetirementEquity"] += latest_ret.get("NPS_TIER1", 0.0)

    total = sum(values.values())
    if total == 0:
        return []

    rows = []
    all_classes = set(list(target.keys()) + list(values.keys()))
    for asset_class in sorted(all_classes):
        current_value  = values.get(asset_class, 0.0)
        current_weight = current_value / total
        target_weight  = target.get(asset_class, 0.0)
        drift          = current_weight - target_weight
        rows.append(AllocationRow(
            asset_class=asset_class,
            current_value_inr=round(current_value, 2),
            current_weight=round(current_weight, 6),
            target_weight=target_weight,
            drift=round(drift, 6),
            rebalance_flag=abs(drift) > _REBALANCE_THRESHOLD,
        ))

    return rows


_RETIREMENT_CLASSES = {"RetirementEquity", "RetirementDebt"}


def compute_rebalance(
    allocation: list,
    total_investable: float,
    settings: dict,
) -> dict:
    """
    Compute rebalance amounts for investable asset classes.

    Returns {asset_class: {"target_value": float, "delta": float}}.
    Positive delta = buy, negative = sell.
    Retirement classes are excluded. Target weights are re-normalized
    among investable classes only.
    """
    if total_investable == 0:
        return {}

    target = settings.get("target_allocation", {})
    investable = [r for r in allocation if r.asset_class not in _RETIREMENT_CLASSES]

    if not investable:
        return {}

    raw_targets = {r.asset_class: target.get(r.asset_class, 0.0) for r in investable}
    target_sum = sum(raw_targets.values())

    if target_sum == 0:
        return {}

    result = {}
    for row in investable:
        norm_weight = raw_targets[row.asset_class] / target_sum
        target_value = total_investable * norm_weight
        delta = target_value - row.current_value_inr
        result[row.asset_class] = {
            "target_value": round(target_value, 2),
            "delta": round(delta, 2),
        }
    return result
