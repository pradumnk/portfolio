from datetime import date
from src.models import Transaction, Holding, Security
from src.validator import validate


def _txn(txn_id, account_id, security_id):
    return Transaction(
        txn_id=txn_id, txn_date=date(2024, 1, 1),
        account_id=account_id, security_id=security_id,
        txn_type="SIP", units=10.0, price_per_unit=100.0,
        gross_amount=-1000.0, fees=0, taxes=0,
        net_amount=-1000.0, currency="INR", fx_rate_inr=1.0,
        net_amount_inr=-1000.0, source_file="test.pdf",
    )


def _sec(sec_id):
    return Security(
        id=sec_id, name=sec_id, type="MutualFund",
        asset_class="IndiaEquity", sub_asset_class="",
        geography="IN", employer_stock=False, liquidity="Liquid",
    )


def _holding_no_price(sec_id):
    return Holding(
        account_id="MF_CAMS_01", security_id=sec_id,
        current_units=10.0, average_cost_inr=100.0,
        current_price_inr=0.0, current_value_inr=0.0,
        book_cost_inr=1000.0, unrealized_gain_inr=-1000.0,
        asset_class="IndiaEquity", employer_stock=False, liquidity_bucket="Liquid",
    )


def test_clean_portfolio_no_warnings():
    warnings = validate([], [], [], [], {}, {})
    assert len(warnings) == 0


def test_orphan_account_id_flagged():
    txns = [_txn("T1", "UNKNOWN_ACCOUNT", "FUND_A")]
    warnings = validate(txns, [], [], [], {"FUND_A": _sec("FUND_A")}, {"MF_CAMS_01": object()})
    assert any("UNKNOWN_ACCOUNT" in w for w in warnings)


def test_duplicate_txn_id_flagged():
    txns = [_txn("T1", "MF_CAMS_01", "FUND_A"), _txn("T1", "MF_CAMS_01", "FUND_A")]
    warnings = validate(txns, [], [], [], {"FUND_A": _sec("FUND_A")}, {"MF_CAMS_01": object()})
    assert any("duplicate" in w.lower() for w in warnings)


def test_missing_price_flagged():
    holdings = [_holding_no_price("FUND_A")]
    warnings = validate([], [], holdings, [], {"FUND_A": _sec("FUND_A")}, {})
    assert any("price" in w.lower() for w in warnings)


def test_unknown_security_flagged():
    txns = [_txn("T1", "MF_CAMS_01", "UNKNOWN_FUND")]
    warnings = validate(txns, [], [], [], {}, {"MF_CAMS_01": object()})
    assert any("UNKNOWN_FUND" in w for w in warnings)


def test_known_account_and_security_no_orphan_warning():
    txns = [_txn("T1", "MF_CAMS_01", "FUND_A")]
    warnings = validate(txns, [], [], [], {"FUND_A": _sec("FUND_A")}, {"MF_CAMS_01": object()})
    assert not any("UNKNOWN" in w or "orphan" in w.lower() for w in warnings)
