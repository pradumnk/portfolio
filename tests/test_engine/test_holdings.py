from datetime import date
from src.models import Lot, Price, Security, Holding
from src.engine.holdings import compute_holdings


def _lot(lot_id, sec_id, account_id, remaining, cost_per_unit, open_date=date(2023, 1, 1)):
    return Lot(
        lot_id=lot_id, account_id=account_id, security_id=sec_id,
        open_txn_id="T1", open_date=open_date,
        open_units=remaining, remaining_units=remaining,
        open_cost_inr=remaining * cost_per_unit,
        cost_per_unit_inr=cost_per_unit,
        lot_type="SIP", asset_class="IndiaEquity",
    )


def _price(sec_id, price_inr, price_date=date(2024, 6, 1)):
    return Price(
        price_date=price_date, security_id=sec_id,
        price=price_inr, currency="INR",
        fx_rate_inr=1.0, price_inr=price_inr, source="manual",
    )


def _sec(sec_id, asset_class="IndiaEquity", employer_stock=False, liquidity="Liquid"):
    return Security(
        id=sec_id, name=sec_id, type="MutualFund",
        asset_class=asset_class, sub_asset_class="",
        geography="IN", employer_stock=employer_stock, liquidity=liquidity,
    )


def test_single_holding_value():
    lots = [_lot("L1", "FUND_A", "ACC1", 100.0, 10.0)]
    prices = [_price("FUND_A", 15.0)]
    securities = {"FUND_A": _sec("FUND_A")}
    holdings = compute_holdings(lots, prices, securities)
    assert len(holdings) == 1
    assert holdings[0].current_units == 100.0
    assert holdings[0].current_value_inr == 1500.0
    assert holdings[0].book_cost_inr == 1000.0
    assert holdings[0].unrealized_gain_inr == 500.0


def test_two_lots_same_security_aggregated():
    lots = [
        _lot("L1", "FUND_A", "ACC1", 100.0, 10.0),
        _lot("L2", "FUND_A", "ACC1", 50.0, 12.0),
    ]
    prices = [_price("FUND_A", 15.0)]
    securities = {"FUND_A": _sec("FUND_A")}
    holdings = compute_holdings(lots, prices, securities)
    assert len(holdings) == 1
    assert holdings[0].current_units == 150.0
    assert holdings[0].book_cost_inr == 1600.0   # 1000 + 600


def test_zero_remaining_lots_excluded():
    lots = [_lot("L1", "FUND_A", "ACC1", 0.0, 10.0)]
    prices = [_price("FUND_A", 15.0)]
    securities = {"FUND_A": _sec("FUND_A")}
    holdings = compute_holdings(lots, prices, securities)
    assert len(holdings) == 0


def test_two_securities_produce_two_holdings():
    lots = [
        _lot("L1", "FUND_A", "ACC1", 100.0, 10.0),
        _lot("L2", "FUND_B", "ACC1", 200.0, 5.0),
    ]
    prices = [_price("FUND_A", 15.0), _price("FUND_B", 8.0)]
    securities = {"FUND_A": _sec("FUND_A"), "FUND_B": _sec("FUND_B")}
    holdings = compute_holdings(lots, prices, securities)
    assert len(holdings) == 2


def test_holdings_sorted_by_value_descending():
    lots = [
        _lot("L1", "FUND_A", "ACC1", 10.0, 10.0),   # value=150
        _lot("L2", "FUND_B", "ACC1", 100.0, 5.0),   # value=800
    ]
    prices = [_price("FUND_A", 15.0), _price("FUND_B", 8.0)]
    securities = {"FUND_A": _sec("FUND_A"), "FUND_B": _sec("FUND_B")}
    holdings = compute_holdings(lots, prices, securities)
    assert holdings[0].security_id == "FUND_B"  # higher value first


def test_average_cost_computed_correctly():
    lots = [
        _lot("L1", "FUND_A", "ACC1", 100.0, 10.0),  # cost 1000
        _lot("L2", "FUND_A", "ACC1", 100.0, 20.0),  # cost 2000
    ]
    prices = [_price("FUND_A", 15.0)]
    securities = {"FUND_A": _sec("FUND_A")}
    holdings = compute_holdings(lots, prices, securities)
    # average cost = (1000+2000)/200 = 15.0
    assert holdings[0].average_cost_inr == 15.0


def test_missing_price_defaults_to_zero_value():
    lots = [_lot("L1", "FUND_A", "ACC1", 100.0, 10.0)]
    securities = {"FUND_A": _sec("FUND_A")}
    holdings = compute_holdings(lots, [], securities)
    assert holdings[0].current_value_inr == 0.0
    assert holdings[0].unrealized_gain_inr == -1000.0  # book cost lost


def test_latest_price_used_when_multiple_prices():
    lots = [_lot("L1", "FUND_A", "ACC1", 100.0, 10.0)]
    prices = [
        _price("FUND_A", 12.0, date(2024, 1, 1)),
        _price("FUND_A", 18.0, date(2024, 6, 1)),  # newer
        _price("FUND_A", 14.0, date(2024, 3, 1)),
    ]
    securities = {"FUND_A": _sec("FUND_A")}
    holdings = compute_holdings(lots, prices, securities)
    assert holdings[0].current_price_inr == 18.0


def test_employer_stock_flag_propagated():
    lots = [_lot("L1", "ACME", "ACC1", 50.0, 400.0)]
    prices = [_price("ACME", 500.0)]
    securities = {"ACME": _sec("ACME", asset_class="USEquity", employer_stock=True)}
    holdings = compute_holdings(lots, prices, securities)
    assert holdings[0].employer_stock is True
    assert holdings[0].asset_class == "USEquity"


def test_asset_class_from_securities():
    lots = [_lot("L1", "FUND_A", "ACC1", 100.0, 10.0)]
    prices = [_price("FUND_A", 15.0)]
    securities = {"FUND_A": _sec("FUND_A", asset_class="Debt")}
    holdings = compute_holdings(lots, prices, securities)
    assert holdings[0].asset_class == "Debt"
