import math
import pytest
from datetime import date
from src.models import Transaction, Holding, Security, BenchmarkPrice
from src.engine.benchmark import (
    compute_fund_xirrs, compute_benchmark_xirr,
    compute_fund_benchmarks, compute_weighted_benchmark,
)


def _txn(sec_id, txn_date, amount, txn_type="SIP"):
    return Transaction(
        txn_id=f"T_{sec_id}_{txn_date}", txn_date=txn_date,
        account_id="ACC1", security_id=sec_id, txn_type=txn_type,
        units=abs(amount) / 10, price_per_unit=10.0,
        gross_amount=amount, fees=0, taxes=0, net_amount=amount,
        currency="INR", fx_rate_inr=1.0, net_amount_inr=amount,
        source_file="test",
    )


def _holding(sec_id, value, asset_class="IndiaEquity"):
    return Holding(
        account_id="ACC1", security_id=sec_id,
        current_units=value / 15, average_cost_inr=10.0,
        current_price_inr=15.0, current_value_inr=value,
        book_cost_inr=value * 0.67, unrealized_gain_inr=value * 0.33,
        asset_class=asset_class, employer_stock=False, liquidity_bucket="Liquid",
    )


def _sec(sec_id, benchmark=None, asset_class="IndiaEquity"):
    return Security(
        id=sec_id, name=f"Test {sec_id}", type="MutualFund",
        asset_class=asset_class, sub_asset_class="Test",
        geography="IN", employer_stock=False, liquidity="Liquid",
        benchmark=benchmark,
    )


def test_fund_xirr_positive_return():
    txns = [_txn("FA", date(2024, 1, 1), -1000), _txn("FA", date(2024, 7, 1), -1000)]
    holdings = [_holding("FA", 2300)]
    secs = {"FA": _sec("FA")}
    result = compute_fund_xirrs(txns, holdings, secs, date(2025, 1, 1))
    assert "FA" in result
    assert result["FA"] > 0


def test_fund_xirr_multiple_funds():
    txns = [_txn("FA", date(2024, 1, 1), -1000), _txn("FB", date(2024, 1, 1), -2000)]
    holdings = [_holding("FA", 1100), _holding("FB", 2200)]
    secs = {"FA": _sec("FA"), "FB": _sec("FB")}
    result = compute_fund_xirrs(txns, holdings, secs, date(2025, 1, 1))
    assert len(result) == 2


def test_fund_xirr_excludes_retirement():
    txns = [_txn("FA", date(2024, 1, 1), -1000)]
    holdings = [_holding("FA", 1100)]
    holdings[0] = Holding(**{**holdings[0].__dict__, "liquidity_bucket": "Retirement"})
    secs = {"FA": Security(
        id="FA", name="Test", type="SyntheticRetirement",
        asset_class="RetirementEquity", sub_asset_class="Test",
        geography="IN", employer_stock=False, liquidity="Retirement",
    )}
    result = compute_fund_xirrs(txns, holdings, secs, date(2025, 1, 1))
    assert result == {}


def test_benchmark_xirr_basic():
    cashflows = [(date(2024, 1, 2), -10000), (date(2024, 7, 1), -10000)]
    bm_prices = [
        BenchmarkPrice(date(2024, 1, 2), 20000, "IDX"),
        BenchmarkPrice(date(2024, 7, 1), 21000, "IDX"),
        BenchmarkPrice(date(2025, 1, 1), 23000, "IDX"),
    ]
    result = compute_benchmark_xirr(cashflows, bm_prices, date(2025, 1, 1))
    assert result is not None
    assert result > 0


def test_benchmark_xirr_empty_inputs():
    assert compute_benchmark_xirr([], [], date(2025, 1, 1)) is None
    assert compute_benchmark_xirr([(date(2024, 1, 1), -1000)], [], date(2025, 1, 1)) is None


def test_benchmark_xirr_cashflow_before_data_skipped():
    cashflows = [(date(2023, 1, 1), -5000), (date(2024, 7, 1), -5000)]
    bm_prices = [
        BenchmarkPrice(date(2024, 6, 1), 20000, "IDX"),
        BenchmarkPrice(date(2024, 7, 1), 20500, "IDX"),
        BenchmarkPrice(date(2025, 1, 1), 22000, "IDX"),
    ]
    result = compute_benchmark_xirr(cashflows, bm_prices, date(2025, 1, 1))
    assert result is not None  # first cashflow skipped, second used


def test_weighted_benchmark():
    fund_bm = [
        {"security_id": "FA", "benchmark_xirr": 0.12},
        {"security_id": "FB", "benchmark_xirr": 0.14},
    ]
    holdings = [_holding("FA", 60000), _holding("FB", 40000)]
    result = compute_weighted_benchmark(fund_bm, holdings)
    # (0.12 * 60000 + 0.14 * 40000) / 100000 = 0.128
    assert result == pytest.approx(0.128, abs=0.001)


def test_weighted_benchmark_nan_skipped():
    fund_bm = [
        {"security_id": "FA", "benchmark_xirr": 0.12},
        {"security_id": "FB", "benchmark_xirr": float("nan")},
    ]
    holdings = [_holding("FA", 60000), _holding("FB", 40000)]
    result = compute_weighted_benchmark(fund_bm, holdings)
    assert result == pytest.approx(0.12, abs=0.001)


def test_funds_without_benchmark_skipped(tmp_path):
    bdir = tmp_path / "benchmarks"
    bdir.mkdir()
    txns = [_txn("FA", date(2024, 1, 1), -1000)]
    holdings = [_holding("FA", 1100)]
    secs = {"FA": _sec("FA", benchmark=None)}
    result = compute_fund_benchmarks(txns, holdings, secs, str(bdir), date(2025, 1, 1))
    assert result == []
