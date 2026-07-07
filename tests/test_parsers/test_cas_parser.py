from datetime import date
from src.parsers.cas_parser import parse_cas_text
from src.models import Security


def _make_securities():
    return {
        "TATA_SMALL_CAP_G": Security(
            id="TATA_SMALL_CAP_G",
            name="Tata Small Cap Fund - Direct Plan - Growth",
            type="MutualFund",
            asset_class="IndiaEquity",
            sub_asset_class="SmallCap",
            geography="IN",
            employer_stock=False,
            liquidity="Liquid",
            isin="INF277K011O1",
        )
    }


# Synthetic CAS text matching CAMS PDF format
SAMPLE_CAS_TEXT = """
Consolidated Account Statement

Folio No: 1234567890 / TEST INVESTOR
PAN: ABCDE1234F

Scheme : Tata Small Cap Fund - Direct Plan - Growth
ISIN   : INF277K011O1
Advisor: ARN-DIRECT

Date          Transaction            Amount         Units      Price    Unit Balance
01-Apr-2023   Opening Balance                                           0.000
05-Apr-2023   Purchase - SIP         (5,000.00)    23.456    213.22 *  23.456
05-May-2023   Purchase - SIP         (5,000.00)    22.183    225.35 *  45.639
10-Jun-2023   Redemption              3,500.00    (14.000)   250.00    31.639

Closing Balance                                                          31.639
"""


def test_parse_sip_transactions():
    txns = parse_cas_text(SAMPLE_CAS_TEXT, "MF_CAMS_01", _make_securities(), "2023_cas.pdf")
    sips = [t for t in txns if t.txn_type == "SIP"]
    assert len(sips) == 2
    assert sips[0].txn_date == date(2023, 4, 5)
    assert sips[0].units == 23.456
    assert sips[0].net_amount == -5000.00
    assert sips[0].net_amount_inr == -5000.00
    assert sips[0].security_id == "TATA_SMALL_CAP_G"
    assert sips[0].account_id == "MF_CAMS_01"
    assert sips[0].currency == "INR"
    assert sips[0].fx_rate_inr == 1.0


def test_parse_redemption():
    txns = parse_cas_text(SAMPLE_CAS_TEXT, "MF_CAMS_01", _make_securities(), "2023_cas.pdf")
    sells = [t for t in txns if t.txn_type == "Sell"]
    assert len(sells) == 1
    assert sells[0].txn_date == date(2023, 6, 10)
    assert sells[0].units < 0           # units leave portfolio
    assert sells[0].net_amount > 0      # cash received


def test_skips_opening_closing_balance():
    txns = parse_cas_text(SAMPLE_CAS_TEXT, "MF_CAMS_01", _make_securities(), "2023_cas.pdf")
    assert len(txns) == 3   # 2 SIPs + 1 Redemption


def test_second_sip_details():
    txns = parse_cas_text(SAMPLE_CAS_TEXT, "MF_CAMS_01", _make_securities(), "2023_cas.pdf")
    sips = [t for t in txns if t.txn_type == "SIP"]
    assert sips[1].txn_date == date(2023, 5, 5)
    assert sips[1].units == 22.183
    assert sips[1].net_amount == -5000.00


def test_isin_detection_maps_to_security_id():
    txns = parse_cas_text(SAMPLE_CAS_TEXT, "MF_CAMS_01", _make_securities(), "2023_cas.pdf")
    assert all(t.security_id == "TATA_SMALL_CAP_G" for t in txns)


def test_txn_ids_are_unique():
    txns = parse_cas_text(SAMPLE_CAS_TEXT, "MF_CAMS_01", _make_securities(), "2023_cas.pdf")
    ids = [t.txn_id for t in txns]
    assert len(ids) == len(set(ids)), "Duplicate transaction IDs detected"


def test_unknown_scheme_produces_no_transactions():
    """If no security matches the scheme, no transactions should be produced."""
    txns = parse_cas_text(SAMPLE_CAS_TEXT, "MF_CAMS_01", {}, "2023_cas.pdf")
    assert txns == []


def test_source_file_recorded():
    txns = parse_cas_text(SAMPLE_CAS_TEXT, "MF_CAMS_01", _make_securities(), "2023_cas.pdf")
    assert all(t.source_file == "2023_cas.pdf" for t in txns)


# Multi-fund CAS text
MULTI_FUND_CAS = """
Scheme : Tata Small Cap Fund - Direct Plan - Growth
ISIN   : INF277K011O1
Advisor: ARN-DIRECT

Date          Transaction            Amount         Units      Price    Unit Balance
01-Jan-2023   Opening Balance                                           0.000
10-Jan-2023   Purchase - SIP         (3,000.00)    15.000    200.00 *  15.000

Closing Balance                                                          15.000

Scheme : Some Unknown Fund - Direct Growth
ISIN   : INF000X00000
Advisor: ARN-DIRECT

Date          Transaction            Amount         Units      Price    Unit Balance
01-Jan-2023   Opening Balance                                           0.000
15-Jan-2023   Purchase               (10,000.00)   50.000    200.00 *  50.000

Closing Balance                                                          50.000
"""


def test_unknown_fund_skipped_known_fund_parsed():
    """Known fund transactions are parsed; unknown fund transactions are skipped."""
    txns = parse_cas_text(MULTI_FUND_CAS, "MF_CAMS_01", _make_securities(), "multi.pdf")
    assert len(txns) == 1
    assert txns[0].security_id == "TATA_SMALL_CAP_G"


# ── MFCentral PDF format: ISIN embedded inline in the scheme description line ─

MFCENTRAL_INLINE_ISIN_CAS = """
Tata Small Cap Fund - Direct Plan - Growth (Advisor: ARN-DIRECT) ISIN: INF277K011O1                    Opening Unit Balance: 100.000

 02-APR-2026                     Purchase SIP-BSE - Instalment No - 23/999 Online                       19,999.00                   556.155             35.96            656.155

 04-MAY-2026                     Systematic Investment (1)                                               19,999.00                   500.081             39.99           1156.236

Closing Unit Balance: 1156.236
"""


def test_inline_isin_detection():
    """ISIN embedded in the scheme description line is detected correctly."""
    txns = parse_cas_text(MFCENTRAL_INLINE_ISIN_CAS, "MF_CAMS_01", _make_securities(), "mfcentral.pdf")
    assert len(txns) == 2
    assert all(t.security_id == "TATA_SMALL_CAP_G" for t in txns)


def test_systematic_investment_maps_to_sip():
    """'Systematic Investment' transaction description is mapped to SIP type."""
    txns = parse_cas_text(MFCENTRAL_INLINE_ISIN_CAS, "MF_CAMS_01", _make_securities(), "mfcentral.pdf")
    sips = [t for t in txns if t.txn_type == "SIP"]
    assert len(sips) == 2   # both Purchase SIP-BSE and Systematic Investment → SIP


# ── Standalone ISIN line (long scheme name wraps, ISIN lands on its own line) ─

STANDALONE_ISIN_CAS = """
HDFC Short Term Debt Fund - Direct Plan - Growth Option (formerly HDFC Short Term Opportunities Fund) (Advisor: INZ000208032/NEXTBILLION TECHNOLOGY      UnitISIN:
                                                                                                                                                    PVT LTD)  Balance:  8,402.708
                                                                                                                                                                   INF277K011O1

 13-APR-2026                     Purchase                                                                    5,000.00                   100.000             50.00            100.000

Closing Unit Balance: 100.000
"""


def test_standalone_isin_line_detection():
    """Bare ISIN code on its own line (HDFC long-name wrap) is detected correctly."""
    txns = parse_cas_text(STANDALONE_ISIN_CAS, "MF_CAMS_01", _make_securities(), "mfcentral.pdf")
    assert len(txns) == 1
    assert txns[0].security_id == "TATA_SMALL_CAP_G"


# ── Cancelled (0-unit) entries are silently skipped ───────────────────────────

CANCELLED_ENTRY_CAS = """
Tata Small Cap Fund - Direct Plan - Growth (Advisor: ARN-DIRECT) ISIN: INF277K011O1                    Opening Unit Balance: 100.000

 02-APR-2026                     Purchase SIP-BSE - Instalment No - 23/999 Online                       19,999.00                   556.155             35.96            656.155

 02-APR-2026                     Cancelled                                                                    0.00                     0.000              0.00            656.155

Closing Unit Balance: 656.155
"""


def test_cancelled_zero_unit_entry_skipped():
    """Cancelled entries with 0 units are not added as transactions."""
    txns = parse_cas_text(CANCELLED_ENTRY_CAS, "MF_CAMS_01", _make_securities(), "mfcentral.pdf")
    assert len(txns) == 1   # only the real purchase; cancelled entry dropped
    assert txns[0].units > 0
