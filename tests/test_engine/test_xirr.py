import math
from datetime import date
from src.engine.xirr import compute_xirr


def test_xirr_known_return():
    # Invest 10000 on Jan 1, receive 11200 one year later ≈ 12% XIRR
    cashflows = [
        (date(2023, 1, 1), -10000.0),
        (date(2024, 1, 1),  11200.0),
    ]
    result = compute_xirr(cashflows)
    assert abs(result - 0.12) < 0.005   # within 0.5%


def test_xirr_monthly_sip():
    # Monthly SIP of 5000 for 12 months, final value 65000 → positive return
    cashflows = [(date(2023, m, 1), -5000.0) for m in range(1, 13)]
    cashflows.append((date(2023, 12, 31), 65000.0))
    result = compute_xirr(cashflows)
    assert result > 0.0


def test_xirr_empty_returns_zero():
    result = compute_xirr([])
    assert result == 0.0


def test_xirr_all_outflows_returns_nan():
    # No inflows — IRR is undefined
    cashflows = [(date(2023, 1, 1), -1000.0), (date(2024, 1, 1), -500.0)]
    result = compute_xirr(cashflows)
    assert math.isnan(result)


def test_xirr_all_inflows_returns_nan():
    # No outflows — IRR is undefined
    cashflows = [(date(2023, 1, 1), 1000.0), (date(2024, 1, 1), 500.0)]
    result = compute_xirr(cashflows)
    assert math.isnan(result)


def test_xirr_order_independent():
    # Shuffled order must produce same result
    cashflows_ordered = [
        (date(2023, 1, 1), -10000.0),
        (date(2023, 6, 1), -5000.0),
        (date(2024, 1, 1),  17000.0),
    ]
    cashflows_shuffled = [
        (date(2024, 1, 1),  17000.0),
        (date(2023, 1, 1), -10000.0),
        (date(2023, 6, 1), -5000.0),
    ]
    r1 = compute_xirr(cashflows_ordered)
    r2 = compute_xirr(cashflows_shuffled)
    assert abs(r1 - r2) < 1e-6


def test_xirr_high_return():
    # Double money in 1 year = 100% XIRR
    cashflows = [
        (date(2023, 1, 1), -10000.0),
        (date(2024, 1, 1),  20000.0),
    ]
    result = compute_xirr(cashflows)
    assert abs(result - 1.0) < 0.01
