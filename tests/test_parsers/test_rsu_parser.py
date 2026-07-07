from datetime import date
from src.parsers.rsu_parser import parse_rsu_csv_text

FX = {date(2026, 3, 18): 87.30, date(2026, 6, 17): 84.50}

SAMPLE_RSU_CSV = """VestDate,AwardID,AwardDate,GrossShares,WithheldShares,NetShares,FMV_USD,Notes
2026-03-18,A001,,,,25,150.00,From Q1 statement
2026-06-17,A002,2025-04-08,40,15,25,200.00,
2026-06-17,A003,2026-03-09,5,2,3,200.00,
"""


def test_row_count():
    txns = parse_rsu_csv_text(SAMPLE_RSU_CSV, "RSU_BROKER_01", "EMPLOYER_STOCK", FX)
    assert len(txns) == 3


def test_rsu_vest_type():
    txns = parse_rsu_csv_text(SAMPLE_RSU_CSV, "RSU_BROKER_01", "EMPLOYER_STOCK", FX)
    assert all(t.txn_type == "RSUVest" for t in txns)


def test_net_shares_used_as_units():
    txns = parse_rsu_csv_text(SAMPLE_RSU_CSV, "RSU_BROKER_01", "EMPLOYER_STOCK", FX)
    assert txns[0].units == 25
    assert txns[1].units == 25
    assert txns[2].units == 3


def test_fmv_used_as_price_per_unit():
    txns = parse_rsu_csv_text(SAMPLE_RSU_CSV, "RSU_BROKER_01", "EMPLOYER_STOCK", FX)
    assert txns[0].price_per_unit == 150.00
    assert txns[1].price_per_unit == 200.00


def test_amount_is_negative_outflow():
    txns = parse_rsu_csv_text(SAMPLE_RSU_CSV, "RSU_BROKER_01", "EMPLOYER_STOCK", FX)
    assert all(t.net_amount < 0 for t in txns)


def test_inr_conversion_first_row():
    txns = parse_rsu_csv_text(SAMPLE_RSU_CSV, "RSU_BROKER_01", "EMPLOYER_STOCK", FX)
    expected = -(25 * 150.00 * 87.30)
    assert abs(txns[0].net_amount_inr - expected) < 1.0


def test_inr_conversion_second_row():
    txns = parse_rsu_csv_text(SAMPLE_RSU_CSV, "RSU_BROKER_01", "EMPLOYER_STOCK", FX)
    expected = -(25 * 200.00 * 84.50)
    assert abs(txns[1].net_amount_inr - expected) < 1.0


def test_currency_is_usd():
    txns = parse_rsu_csv_text(SAMPLE_RSU_CSV, "RSU_BROKER_01", "EMPLOYER_STOCK", FX)
    assert all(t.currency == "USD" for t in txns)


def test_security_and_account_ids():
    txns = parse_rsu_csv_text(SAMPLE_RSU_CSV, "RSU_BROKER_01", "EMPLOYER_STOCK", FX)
    assert all(t.security_id == "EMPLOYER_STOCK" for t in txns)
    assert all(t.account_id == "RSU_BROKER_01" for t in txns)


def test_txn_ids_unique():
    txns = parse_rsu_csv_text(SAMPLE_RSU_CSV, "RSU_BROKER_01", "EMPLOYER_STOCK", FX)
    ids = [t.txn_id for t in txns]
    assert len(ids) == len(set(ids))


def test_fallback_fx_rate_used_when_date_missing():
    txns = parse_rsu_csv_text(SAMPLE_RSU_CSV, "RSU_BROKER_01", "EMPLOYER_STOCK", {})
    assert all(t.fx_rate_inr > 0 for t in txns)


def test_empty_csv_returns_empty_list():
    txns = parse_rsu_csv_text(
        "VestDate,AwardID,AwardDate,GrossShares,WithheldShares,NetShares,FMV_USD,Notes\n",
        "RSU_BROKER_01", "EMPLOYER_STOCK", FX,
    )
    assert txns == []
