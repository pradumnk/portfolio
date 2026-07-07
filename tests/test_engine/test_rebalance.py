import pytest
from src.models import AllocationRow
from src.engine.allocation import compute_rebalance

SETTINGS = {
    "target_allocation": {
        "IndiaEquity": 0.40, "EmployerStock": 0.20, "USEquity": 0.00,
        "Debt": 0.10, "RetirementEquity": 0.15, "RetirementDebt": 0.15, "Cash": 0.00,
    }
}


def _alloc(asset_class, value, weight, target, drift, flag=False):
    return AllocationRow(asset_class, value, weight, target, drift, flag)


def test_investable_only_excludes_retirement():
    alloc = [
        _alloc("IndiaEquity", 40000, 0.40, 0.40, 0.00),
        _alloc("EmployerStock", 20000, 0.20, 0.20, 0.00),
        _alloc("Debt", 10000, 0.10, 0.10, 0.00),
        _alloc("RetirementEquity", 15000, 0.15, 0.15, 0.00),
        _alloc("RetirementDebt", 15000, 0.15, 0.15, 0.00),
    ]
    result = compute_rebalance(alloc, 70000, SETTINGS)
    assert "RetirementEquity" not in result
    assert "RetirementDebt" not in result
    assert "IndiaEquity" in result


def test_renormalized_weights_sum_to_one():
    alloc = [
        _alloc("IndiaEquity", 50000, 0.50, 0.40, 0.10, True),
        _alloc("Debt", 20000, 0.20, 0.10, 0.10, True),
        _alloc("RetirementEquity", 30000, 0.30, 0.15, 0.15),
    ]
    result = compute_rebalance(alloc, 70000, SETTINGS)
    total_target = sum(v["target_value"] for v in result.values())
    assert total_target == pytest.approx(70000, abs=1)


def test_delta_signs_correct():
    alloc = [
        _alloc("IndiaEquity", 30000, 0.30, 0.40, -0.10, True),
        _alloc("EmployerStock", 40000, 0.40, 0.20, 0.20, True),
        _alloc("Debt", 10000, 0.10, 0.10, 0.00),
        _alloc("USEquity", 0, 0.0, 0.0, 0.0),
        _alloc("Cash", 0, 0.0, 0.0, 0.0),
        _alloc("RetirementEquity", 10000, 0.10, 0.15, -0.05),
        _alloc("RetirementDebt", 10000, 0.10, 0.15, -0.05),
    ]
    result = compute_rebalance(alloc, 80000, SETTINGS)
    assert result["IndiaEquity"]["delta"] > 0     # buy
    assert result["EmployerStock"]["delta"] < 0   # sell


def test_zero_drift_returns_zero_delta():
    result = compute_rebalance(
        [_alloc("IndiaEquity", 40000, 0.571, 0.571, 0.0)],
        40000,
        {"target_allocation": {"IndiaEquity": 1.0}},
    )
    assert result["IndiaEquity"]["delta"] == pytest.approx(0.0, abs=1)


def test_empty_allocation_returns_empty():
    assert compute_rebalance([], 0, SETTINGS) == {}
