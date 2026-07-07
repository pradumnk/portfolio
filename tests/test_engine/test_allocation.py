import pytest
from datetime import date
from src.models import Holding, AllocationRow, RetirementSnapshot
from src.engine.allocation import compute_allocation


def _holding(sec_id, value, asset_class, employer_stock=False, liquidity="Liquid"):
    return Holding(
        account_id="ACC1", security_id=sec_id,
        current_units=1.0, average_cost_inr=value,
        current_price_inr=value, current_value_inr=value,
        book_cost_inr=value, unrealized_gain_inr=0,
        asset_class=asset_class, employer_stock=employer_stock,
        liquidity_bucket=liquidity,
    )


def _ret(account_id, balance, month=date(2024, 5, 1)):
    return RetirementSnapshot(
        month=month, account_id=account_id,
        employee_contribution=0, employer_contribution=0,
        interest_or_returns=0, closing_balance=balance,
    )


SETTINGS = {
    "target_allocation": {
        "IndiaEquity":      0.40,
        "USEquity":         0.15,
        "Debt":             0.10,
        "RetirementEquity": 0.15,
        "RetirementDebt":   0.15,
        "EmployerStock":    0.05,
        "Cash":             0.00,
    }
}


def test_allocation_weights_sum_to_one():
    holdings = [
        _holding("A", 40000, "IndiaEquity"),
        _holding("B", 15000, "USEquity"),
        _holding("C", 15000, "Debt"),
        _holding("D", 30000, "EmployerStock", employer_stock=True),
    ]
    retirement = [_ret("EPF_MAIN", 80000), _ret("NPS_TIER1", 20000)]
    rows = compute_allocation(holdings, retirement, SETTINGS)
    total_weight = sum(r.current_weight for r in rows)
    assert abs(total_weight - 1.0) < 0.001


def test_retirement_balances_included_in_total():
    holdings = [_holding("A", 100000, "IndiaEquity")]
    retirement = [_ret("EPF_MAIN", 50000), _ret("NPS_TIER1", 50000)]
    rows = compute_allocation(holdings, retirement, SETTINGS)
    # Total = 100000 + 50000 + 50000 = 200000
    india_row = next(r for r in rows if r.asset_class == "IndiaEquity")
    assert india_row.current_weight == pytest.approx(0.5, abs=0.001)


def test_employer_stock_weight():
    holdings = [
        _holding("A", 80000, "IndiaEquity"),
        _holding("B", 20000, "EmployerStock", employer_stock=True),
    ]
    rows = compute_allocation(holdings, [], {"target_allocation": {"IndiaEquity": 0.9, "EmployerStock": 0.1}})
    employer_row = next(r for r in rows if r.asset_class == "EmployerStock")
    assert employer_row.current_weight == pytest.approx(0.20, abs=0.001)


def test_rebalance_flag_set_when_drift_over_5pct():
    # EmployerStock at 20% vs target 5% → drift 15% → flagged
    holdings = [
        _holding("A", 80000, "IndiaEquity"),
        _holding("B", 20000, "EmployerStock", employer_stock=True),
    ]
    rows = compute_allocation(holdings, [], {"target_allocation": {"IndiaEquity": 0.95, "EmployerStock": 0.05}})
    employer_row = next(r for r in rows if r.asset_class == "EmployerStock")
    assert employer_row.rebalance_flag is True


def test_rebalance_flag_clear_when_within_5pct():
    # IndiaEquity at 80% vs target 80% → no flag
    holdings = [
        _holding("A", 80000, "IndiaEquity"),
        _holding("B", 20000, "EmployerStock", employer_stock=True),
    ]
    rows = compute_allocation(holdings, [], {"target_allocation": {"IndiaEquity": 0.80, "EmployerStock": 0.20}})
    india_row = next(r for r in rows if r.asset_class == "IndiaEquity")
    assert india_row.rebalance_flag is False


def test_latest_retirement_snapshot_used():
    # Two snapshots for EPF; only latest balance should count
    retirement = [
        _ret("EPF_MAIN", 90000, month=date(2024, 4, 1)),
        _ret("EPF_MAIN", 100000, month=date(2024, 5, 1)),  # newer
    ]
    holdings = [_holding("A", 100000, "IndiaEquity")]
    rows = compute_allocation(holdings, retirement, SETTINGS)
    ret_debt_row = next(r for r in rows if r.asset_class == "RetirementDebt")
    # 100000 EPF out of total (100000 + 100000) = 50%
    assert ret_debt_row.current_value_inr == 100000.0


def test_empty_holdings_and_retirement_returns_empty():
    rows = compute_allocation([], [], SETTINGS)
    assert rows == []
