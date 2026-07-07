from datetime import date
from src.models import Lot, Security
from src.engine.tax import classify_lots

SETTINGS = {
    "tax_rules": {
        "equity_stcg_months":    12,
        "us_equity_stcg_months": 24,
    }
}


def _equity_sec(sec_id):
    return Security(
        id=sec_id, name=sec_id, type="MutualFund",
        asset_class="IndiaEquity", sub_asset_class="",
        geography="IN", employer_stock=False, liquidity="Liquid",
    )


def _debt_sec(sec_id):
    return Security(
        id=sec_id, name=sec_id, type="MutualFund",
        asset_class="Debt", sub_asset_class="",
        geography="IN", employer_stock=False, liquidity="Liquid",
    )


def _lot(lot_id, sec_id, open_date, remaining=100.0, asset_class="IndiaEquity"):
    return Lot(
        lot_id=lot_id, account_id="ACC1", security_id=sec_id,
        open_txn_id="T1", open_date=open_date,
        open_units=remaining, remaining_units=remaining,
        open_cost_inr=remaining * 10, cost_per_unit_inr=10.0,
        lot_type="SIP", asset_class=asset_class,
        holding_period_start=open_date,
    )


def test_equity_lot_held_over_12_months_is_ltcg():
    lots = [_lot("L1", "FUND_A", date(2022, 1, 1))]
    securities = {"FUND_A": _equity_sec("FUND_A")}
    result = classify_lots(lots, securities, date(2024, 1, 2), SETTINGS)
    assert result[0]["tax_category"] == "LTCG"


def test_equity_lot_held_under_12_months_is_stcg():
    lots = [_lot("L1", "FUND_A", date(2024, 1, 1))]
    securities = {"FUND_A": _equity_sec("FUND_A")}
    result = classify_lots(lots, securities, date(2024, 6, 1), SETTINGS)
    assert result[0]["tax_category"] == "STCG"


def test_debt_always_stcg_regardless_of_holding_period():
    """Finance Act 2023 (Sec 50AA): debt MFs always STCG, no matter how long held."""
    lots = [_lot("L1", "DEBT_A", date(2021, 1, 1), asset_class="Debt")]
    securities = {"DEBT_A": _debt_sec("DEBT_A")}
    # 5 years held — would have been LTCG under old rules, must be STCG now
    result = classify_lots(lots, securities, date(2026, 2, 1), SETTINGS)
    assert result[0]["tax_category"] == "STCG"


def test_debt_bought_recently_is_stcg():
    """Debt bought recently is STCG (consistent with old rule too)."""
    lots = [_lot("L1", "DEBT_A", date(2025, 6, 1), asset_class="Debt")]
    securities = {"DEBT_A": _debt_sec("DEBT_A")}
    result = classify_lots(lots, securities, date(2026, 1, 1), SETTINGS)
    assert result[0]["tax_category"] == "STCG"


def test_zero_remaining_lots_excluded():
    lots = [_lot("L1", "FUND_A", date(2020, 1, 1), remaining=0.0)]
    securities = {"FUND_A": _equity_sec("FUND_A")}
    result = classify_lots(lots, securities, date(2024, 1, 1), SETTINGS)
    assert result == []


def test_holding_months_computed():
    lots = [_lot("L1", "FUND_A", date(2023, 1, 1))]
    securities = {"FUND_A": _equity_sec("FUND_A")}
    result = classify_lots(lots, securities, date(2024, 1, 1), SETTINGS)
    assert result[0]["holding_months"] == 12


def _us_eq_sec(sec_id):
    return Security(
        id=sec_id, name=sec_id, type="EmployerStock",
        asset_class="USEquity", sub_asset_class="",
        geography="US", employer_stock=False, liquidity="Liquid",
    )


def _employer_sec(sec_id):
    return Security(
        id=sec_id, name=sec_id, type="EmployerStock",
        asset_class="EmployerStock", sub_asset_class="",
        geography="US", employer_stock=True, liquidity="Liquid",
    )


def test_employer_stock_held_5_months_is_stcg():
    """5 months < 24 (US equity threshold) → STCG."""
    lots = [_lot("L1", "ACME", date(2024, 1, 1), asset_class="EmployerStock")]
    result = classify_lots(lots, {"ACME": _employer_sec("ACME")}, date(2024, 6, 1), SETTINGS)
    assert result[0]["tax_category"] == "STCG"


def test_us_equity_held_13_months_is_stcg():
    """13 months < 24: STCG for foreign equity (would be LTCG under old 12-month rule)."""
    lots = [_lot("L1", "ACME", date(2023, 1, 1), asset_class="USEquity")]
    result = classify_lots(lots, {"ACME": _us_eq_sec("ACME")}, date(2024, 2, 1), SETTINGS)
    assert result[0]["tax_category"] == "STCG"


def test_us_equity_held_25_months_is_ltcg():
    """25 months >= 24: LTCG for foreign equity."""
    lots = [_lot("L1", "ACME", date(2022, 1, 1), asset_class="USEquity")]
    result = classify_lots(lots, {"ACME": _us_eq_sec("ACME")}, date(2024, 2, 1), SETTINGS)
    assert result[0]["tax_category"] == "LTCG"


def test_employer_stock_held_25_months_is_ltcg():
    """EmployerStock also uses 24-month US equity threshold."""
    lots = [_lot("L1", "ACME", date(2022, 1, 1), asset_class="EmployerStock")]
    result = classify_lots(lots, {"ACME": _employer_sec("ACME")}, date(2024, 2, 1), SETTINGS)
    assert result[0]["tax_category"] == "LTCG"


def test_india_equity_held_13_months_is_ltcg():
    """IndiaEquity still uses 12-month threshold — 13 months is LTCG."""
    lots = [_lot("L1", "FUND_A", date(2023, 1, 1))]
    result = classify_lots(lots, {"FUND_A": _equity_sec("FUND_A")}, date(2024, 2, 1), SETTINGS)
    assert result[0]["tax_category"] == "LTCG"


def test_book_cost_in_result():
    lots = [_lot("L1", "FUND_A", date(2022, 1, 1), remaining=50.0)]
    securities = {"FUND_A": _equity_sec("FUND_A")}
    result = classify_lots(lots, securities, date(2024, 1, 1), SETTINGS)
    assert result[0]["book_cost_inr"] == 500.0  # 50 * 10
