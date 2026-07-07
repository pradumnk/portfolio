import math
from bot.cache import PortfolioCache
from bot.formatters import (
    format_networth, format_xirr, format_allocation,
    format_tax, format_refresh_summary,
)


def _cache(**overrides):
    defaults = dict(
        as_of_date="2026-06-27", net_worth=12345678, investable=9234567,
        retirement=3111111, employer_stock_value=4567890,
        employer_stock_weight=0.37, xirr_india=0.142, xirr_us=0.315,
        weighted_benchmark_xirr=0.121, weighted_alpha=0.021,
        fund_benchmarks=[],
        allocation=[
            {"asset_class": "IndiaEquity", "current_weight": 0.28, "target_weight": 0.40,
             "drift": -0.12, "rebalance_flag": True, "current_value": 3500000,
             "target_value": 5000000, "rebalance_amount": 1500000},
            {"asset_class": "EmployerStock", "current_weight": 0.49, "target_weight": 0.20,
             "drift": 0.29, "rebalance_flag": True, "current_value": 4567890,
             "target_value": 2500000, "rebalance_amount": -2067890},
        ],
        tax_lots=[
            {"lot_id": "L1", "security_id": "FUND_A", "holding_months": 14,
             "tax_category": "LTCG", "book_cost": 10000, "unrealized_gain": -3240},
        ],
        holdings_top10=[], alerts=["Test alert"],
    )
    defaults.update(overrides)
    return PortfolioCache(**defaults)


def test_format_networth():
    text = format_networth(_cache())
    assert "1.23 Cr" in text or "12345678" in text
    assert "Investable" in text


def test_format_xirr_with_benchmark():
    text = format_xirr(_cache())
    assert "14.2%" in text
    assert "Benchmark" in text
    assert "Alpha" in text


def test_format_xirr_without_benchmark():
    text = format_xirr(_cache(weighted_benchmark_xirr=float("nan")))
    assert "14.2%" in text
    assert "Benchmark" not in text


def test_format_allocation():
    text = format_allocation(_cache())
    assert "IndiaEquity" in text
    assert "EmployerStock" in text


def test_format_tax():
    text = format_tax(_cache())
    assert "Tax Summary" in text


def test_format_refresh_summary():
    text = format_refresh_summary(_cache())
    assert "Portfolio Refresh" in text
    assert "Test alert" in text


def test_format_tax_v3():
    cache = _cache(
        capital_gains=[{
            "fy": "2026-27", "stcg_111a": 18500, "ltcg_112a": 0,
            "foreign_stcg": 0, "foreign_ltcg": 0, "net": 18500,
            "exemption": 0, "net_taxable": 0,
        }],
        harvest_plan={
            "fy": "2026-27", "harvestable_loss": -9040,
            "lots_count": 2, "net_taxable_after": 0,
            "action_needed": False, "exemption_remaining": 83000,
        },
        income_summary=[{"fy": "2026-27", "total": 6600, "dividends": 6600,
                         "fd_interest": 0, "bond_coupons": 0}],
    )
    text = format_tax(cache)
    assert "FY 2026-27" in text
    assert "STCG:" in text
    assert "Harvestable loss" in text
