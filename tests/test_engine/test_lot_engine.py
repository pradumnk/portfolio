from datetime import date
from src.models import Transaction, Lot
from src.engine.lot_engine import build_lots


def _buy(txn_id, txn_date, security_id, units, price, account_id="MF_CAMS_01"):
    return Transaction(
        txn_id=txn_id, txn_date=txn_date, account_id=account_id,
        security_id=security_id, txn_type="SIP",
        units=units, price_per_unit=price,
        gross_amount=-(units * price), fees=0, taxes=0,
        net_amount=-(units * price), currency="INR", fx_rate_inr=1.0,
        net_amount_inr=-(units * price), source_file="test",
    )


def _sell(txn_id, txn_date, security_id, units, price, account_id="MF_CAMS_01"):
    return Transaction(
        txn_id=txn_id, txn_date=txn_date, account_id=account_id,
        security_id=security_id, txn_type="Sell",
        units=-abs(units), price_per_unit=price,
        gross_amount=abs(units) * price, fees=0, taxes=0,
        net_amount=abs(units) * price, currency="INR", fx_rate_inr=1.0,
        net_amount_inr=abs(units) * price, source_file="test",
    )


def test_single_buy_creates_one_lot():
    txns = [_buy("T1", date(2023, 1, 1), "FUND_A", 100.0, 10.0)]
    lots = build_lots(txns)
    assert len(lots) == 1
    assert lots[0].open_units == 100.0
    assert lots[0].remaining_units == 100.0
    assert lots[0].cost_per_unit_inr == 10.0


def test_fifo_sell_reduces_oldest_lot_first():
    txns = [
        _buy("T1", date(2023, 1, 1), "FUND_A", 100.0, 10.0),
        _buy("T2", date(2023, 6, 1), "FUND_A", 50.0, 12.0),
        _sell("T3", date(2023, 12, 1), "FUND_A", 80.0, 15.0),
    ]
    lots = build_lots(txns)
    lot_t1 = next(l for l in lots if l.open_txn_id == "T1")
    lot_t2 = next(l for l in lots if l.open_txn_id == "T2")
    assert lot_t1.remaining_units == 20.0
    assert lot_t2.remaining_units == 50.0   # untouched


def test_sell_spanning_two_lots():
    txns = [
        _buy("T1", date(2023, 1, 1), "FUND_A", 50.0, 10.0),
        _buy("T2", date(2023, 6, 1), "FUND_A", 50.0, 12.0),
        _sell("T3", date(2023, 12, 1), "FUND_A", 70.0, 15.0),
    ]
    lots = build_lots(txns)
    lot_t1 = next(l for l in lots if l.open_txn_id == "T1")
    lot_t2 = next(l for l in lots if l.open_txn_id == "T2")
    assert lot_t1.remaining_units == 0.0   # fully consumed
    assert lot_t2.remaining_units == 30.0  # 50 - 20 = 30


def test_rsu_vest_creates_lot_with_vested_flag():
    vest = Transaction(
        txn_id="R1", txn_date=date(2024, 1, 15),
        account_id="RSU_BROKER_01", security_id="ACME_RSU",
        txn_type="RSUVest", units=50.0, price_per_unit=45.20,
        gross_amount=-2260.0, fees=0, taxes=0,
        net_amount=-2260.0, currency="USD", fx_rate_inr=83.10,
        net_amount_inr=-2260.0 * 83.10, source_file="rsu.csv",
    )
    lots = build_lots([vest])
    assert len(lots) == 1
    assert lots[0].vested_flag is True
    assert lots[0].lot_type == "RSUVest"


def test_empty_transactions_returns_empty_lots():
    assert build_lots([]) == []


def test_lots_isolated_per_security():
    """Sells on FUND_B must not reduce FUND_A lots."""
    txns = [
        _buy("T1", date(2023, 1, 1), "FUND_A", 100.0, 10.0),
        _sell("T2", date(2023, 6, 1), "FUND_B", 50.0, 10.0),  # different security
    ]
    lots = build_lots(txns)
    lot_a = next(l for l in lots if l.security_id == "FUND_A")
    assert lot_a.remaining_units == 100.0  # untouched


def test_lots_isolated_per_account():
    """Sells in account B must not reduce lots in account A."""
    txns = [
        _buy("T1", date(2023, 1, 1), "FUND_A", 100.0, 10.0, account_id="ACC_A"),
        _sell("T2", date(2023, 6, 1), "FUND_A", 50.0, 10.0, account_id="ACC_B"),
    ]
    lots = build_lots(txns)
    lot_a = next(l for l in lots if l.account_id == "ACC_A")
    assert lot_a.remaining_units == 100.0


def test_full_sell_zeroes_lot():
    txns = [
        _buy("T1", date(2023, 1, 1), "FUND_A", 100.0, 10.0),
        _sell("T2", date(2023, 12, 1), "FUND_A", 100.0, 15.0),
    ]
    lots = build_lots(txns)
    assert lots[0].remaining_units == 0.0


def test_lot_cost_per_unit_correct():
    txns = [_buy("T1", date(2023, 1, 1), "FUND_A", 25.0, 200.0)]
    lots = build_lots(txns)
    assert lots[0].cost_per_unit_inr == 200.0
    assert lots[0].open_cost_inr == 5000.0
