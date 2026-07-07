from datetime import date
from src.parsers.kite_parser import (
    parse_kite_csv_text, parse_corporate_actions_text,
    apply_corporate_actions, discover_securities,
)
from src.models import Lot


KITE_CSV = """\
trade_date,symbol,exchange,segment,trade_type,quantity,price,order_id
2025-03-10,RELIANCE,NSE,EQ,buy,10,2450.50,ORD001
2025-03-10,TCS,NSE,EQ,buy,5,3800.00,ORD002
2025-06-15,RELIANCE,NSE,EQ,sell,5,2600.00,ORD003
2025-07-20,RELIANCE,BSE,EQ,buy,3,2500.00,ORD004
"""


def test_parse_kite_csv_text_count():
    txns = parse_kite_csv_text(KITE_CSV, "KITE_01", 1.0)
    assert len(txns) == 4


def test_parse_kite_csv_text_buy():
    txns = parse_kite_csv_text(KITE_CSV, "KITE_01", 1.0)
    buy = txns[0]
    assert buy.txn_type == "StockBuy"
    assert buy.security_id == "RELIANCE"
    assert buy.units == 10.0
    assert buy.price_per_unit == 2450.50
    assert buy.gross_amount == -24505.0  # outflow
    assert buy.txn_date == date(2025, 3, 10)
    assert buy.account_id == "KITE_01"


def test_parse_kite_csv_text_sell():
    txns = parse_kite_csv_text(KITE_CSV, "KITE_01", 1.0)
    sell = txns[2]
    assert sell.txn_type == "StockSell"
    assert sell.units == -5.0  # negative for sells
    assert sell.gross_amount == 13000.0  # inflow


def test_parse_kite_csv_text_bse_trade():
    txns = parse_kite_csv_text(KITE_CSV, "KITE_01", 1.0)
    bse = txns[3]
    assert bse.security_id == "RELIANCE"  # same symbol regardless of exchange


def test_parse_kite_csv_text_empty():
    txns = parse_kite_csv_text(
        "trade_date,symbol,exchange,segment,trade_type,quantity,price,order_id\n",
        "KITE_01", 1.0,
    )
    assert txns == []


CORP_ACTIONS = """\
Date,Symbol,Action,Ratio
2024-03-15,RELIANCE,Split,1:5
2023-07-20,TCS,Bonus,1:1
"""


def test_parse_corporate_actions():
    actions = parse_corporate_actions_text(CORP_ACTIONS)
    assert len(actions) == 2
    assert actions[0]["symbol"] == "TCS"  # sorted by date
    assert actions[1]["symbol"] == "RELIANCE"
    assert actions[1]["action"] == "Split"
    assert actions[1]["ratio_from"] == 1
    assert actions[1]["ratio_to"] == 5


def test_apply_split():
    lot = Lot(
        lot_id="L001", account_id="KITE_01", security_id="RELIANCE",
        open_txn_id="T001", open_date=date(2023, 1, 1),
        open_units=10.0, remaining_units=10.0,
        open_cost_inr=24500.0, cost_per_unit_inr=2450.0,
        lot_type="StockBuy", asset_class="DirectEquity",
    )
    actions = [{"date": date(2024, 3, 15), "symbol": "RELIANCE",
                "action": "Split", "ratio_from": 1, "ratio_to": 5}]
    apply_corporate_actions([lot], actions)
    assert lot.open_units == 50.0
    assert lot.remaining_units == 50.0
    assert lot.cost_per_unit_inr == 490.0  # 24500 / 50
    assert lot.open_cost_inr == 24500.0    # total cost unchanged


def test_apply_bonus():
    lot = Lot(
        lot_id="L001", account_id="KITE_01", security_id="TCS",
        open_txn_id="T001", open_date=date(2023, 1, 1),
        open_units=10.0, remaining_units=10.0,
        open_cost_inr=38000.0, cost_per_unit_inr=3800.0,
        lot_type="StockBuy", asset_class="DirectEquity",
    )
    actions = [{"date": date(2023, 7, 20), "symbol": "TCS",
                "action": "Bonus", "ratio_from": 1, "ratio_to": 1}]
    apply_corporate_actions([lot], actions)
    # 1:1 bonus: 10 original + 10 bonus = 20
    assert lot.open_units == 20.0
    assert lot.remaining_units == 20.0
    assert lot.cost_per_unit_inr == 1900.0  # 38000 / 20


def test_corporate_action_skips_wrong_symbol():
    lot = Lot(
        lot_id="L001", account_id="KITE_01", security_id="INFY",
        open_txn_id="T001", open_date=date(2023, 1, 1),
        open_units=10.0, remaining_units=10.0,
        open_cost_inr=15000.0, cost_per_unit_inr=1500.0,
        lot_type="StockBuy", asset_class="DirectEquity",
    )
    actions = [{"date": date(2024, 3, 15), "symbol": "RELIANCE",
                "action": "Split", "ratio_from": 1, "ratio_to": 5}]
    apply_corporate_actions([lot], actions)
    assert lot.open_units == 10.0  # unchanged


def test_discover_securities():
    txns = parse_kite_csv_text(KITE_CSV, "KITE_01", 1.0)
    securities = discover_securities(txns)
    assert "RELIANCE" in securities
    assert "TCS" in securities
    assert securities["RELIANCE"].asset_class == "DirectEquity"
    assert securities["RELIANCE"].liquidity == "Liquid"
