from datetime import date
from src.parsers.espp_parser import parse_espp_csv_text

FX = {date(2026, 2, 27): 87.10}

SAMPLE_ESPP_CSV = """PurchaseDate,Shares,PurchasePrice_USD,PurchaseFMV_USD,OfferingFMV_USD,Notes
2026-02-27,30,85.00,100.00,160.00,
"""


def test_row_count():
    txns = parse_espp_csv_text(SAMPLE_ESPP_CSV, "ESPP_BROKER_01", "EMPLOYER_STOCK", FX)
    assert len(txns) == 1


def test_espp_purchase_type():
    txns = parse_espp_csv_text(SAMPLE_ESPP_CSV, "ESPP_BROKER_01", "EMPLOYER_STOCK", FX)
    assert txns[0].txn_type == "ESPPPurchase"


def test_shares_as_units():
    txns = parse_espp_csv_text(SAMPLE_ESPP_CSV, "ESPP_BROKER_01", "EMPLOYER_STOCK", FX)
    assert txns[0].units == 30


def test_purchase_price_as_price_per_unit():
    txns = parse_espp_csv_text(SAMPLE_ESPP_CSV, "ESPP_BROKER_01", "EMPLOYER_STOCK", FX)
    assert txns[0].price_per_unit == 85.00


def test_amount_is_negative_outflow():
    txns = parse_espp_csv_text(SAMPLE_ESPP_CSV, "ESPP_BROKER_01", "EMPLOYER_STOCK", FX)
    assert txns[0].net_amount < 0
    assert abs(txns[0].net_amount - -(30 * 85.00)) < 0.01


def test_inr_conversion():
    txns = parse_espp_csv_text(SAMPLE_ESPP_CSV, "ESPP_BROKER_01", "EMPLOYER_STOCK", FX)
    assert txns[0].fx_rate_inr == 87.10
    expected = -(30 * 85.00 * 87.10)
    assert abs(txns[0].net_amount_inr - expected) < 1.0


def test_currency_is_usd():
    txns = parse_espp_csv_text(SAMPLE_ESPP_CSV, "ESPP_BROKER_01", "EMPLOYER_STOCK", FX)
    assert txns[0].currency == "USD"


def test_security_and_account_ids():
    txns = parse_espp_csv_text(SAMPLE_ESPP_CSV, "ESPP_BROKER_01", "EMPLOYER_STOCK", FX)
    assert txns[0].security_id == "EMPLOYER_STOCK"
    assert txns[0].account_id == "ESPP_BROKER_01"


def test_txn_ids_unique():
    # Add a second row to verify uniqueness
    csv = SAMPLE_ESPP_CSV + "2026-08-01,25,95.00,112.00,178.00,\n"
    txns = parse_espp_csv_text(csv, "ESPP_BROKER_01", "EMPLOYER_STOCK", FX)
    ids = [t.txn_id for t in txns]
    assert len(ids) == len(set(ids))


def test_fallback_fx_rate_when_date_missing():
    txns = parse_espp_csv_text(SAMPLE_ESPP_CSV, "ESPP_BROKER_01", "EMPLOYER_STOCK", {})
    assert txns[0].fx_rate_inr > 0


def test_empty_csv_returns_empty_list():
    txns = parse_espp_csv_text(
        "PurchaseDate,Shares,PurchasePrice_USD,PurchaseFMV_USD,OfferingFMV_USD,Notes\n",
        "ESPP_BROKER_01", "EMPLOYER_STOCK", FX,
    )
    assert txns == []
