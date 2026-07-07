from datetime import date
from src.engine.itr import compute_capital_gains
from src.models import Lot, Transaction, Security, GainRow


def _security(sid, asset_class="IndiaEquity"):
    return Security(id=sid, name=sid, type="MutualFund",
                    asset_class=asset_class, sub_asset_class="",
                    geography="IN", employer_stock=False, liquidity="Liquid")


def _lot(sid, open_date, units, cost, remaining=0):
    return Lot(
        lot_id=f"L_{sid}_{open_date}", account_id="MF_01", security_id=sid,
        open_txn_id=f"T_{sid}", open_date=open_date,
        open_units=units, remaining_units=remaining,
        open_cost_inr=cost, cost_per_unit_inr=cost / units,
        lot_type="SIP", asset_class="IndiaEquity",
    )


def _sell_txn(sid, sell_date, units, proceeds):
    return Transaction(
        txn_id=f"SELL_{sid}_{sell_date}", txn_date=sell_date,
        account_id="MF_01", security_id=sid, txn_type="Sell",
        units=-units, price_per_unit=proceeds / units,
        gross_amount=proceeds, fees=0, taxes=0, net_amount=proceeds,
        currency="INR", fx_rate_inr=1.0, net_amount_inr=proceeds,
        source_file="cas",
    )


SETTINGS = {"tax_rules": {"equity_stcg_months": 12, "us_equity_stcg_months": 24}}


def test_basic_capital_gains():
    securities = {"FUND_A": _security("FUND_A")}
    lot = _lot("FUND_A", date(2025, 6, 15), 100, 50000, remaining=0)  # fully sold
    txn = _sell_txn("FUND_A", date(2027, 1, 20), 100, 68500)
    report = compute_capital_gains([lot], [txn], securities, SETTINGS)
    assert len(report.fy_reports) == 1
    fy = report.fy_reports[0]
    assert fy.fy == "2026-27"
    assert fy.net_realised == 18500.0


def test_stcg_classification():
    securities = {"FUND_A": _security("FUND_A")}
    lot = _lot("FUND_A", date(2026, 8, 1), 100, 50000, remaining=0)
    txn = _sell_txn("FUND_A", date(2027, 1, 20), 100, 68500)  # held < 12 months
    report = compute_capital_gains([lot], [txn], securities, SETTINGS)
    fy = report.fy_reports[0]
    assert len(fy.schedule_111a) == 1  # STCG
    assert fy.schedule_111a[0].gain_loss == 18500.0


def test_ltcg_exemption():
    securities = {"FUND_A": _security("FUND_A")}
    lot = _lot("FUND_A", date(2025, 1, 1), 100, 50000, remaining=0)
    txn = _sell_txn("FUND_A", date(2026, 6, 1), 100, 200000)  # held > 12 months, gain 150000
    report = compute_capital_gains([lot], [txn], securities, SETTINGS)
    fy = report.fy_reports[0]
    assert fy.ltcg_exemption_used == 125000.0
    assert fy.net_taxable_ltcg == 25000.0  # 150000 - 125000


def test_multiple_fys():
    securities = {"FUND_A": _security("FUND_A")}
    lot1 = _lot("FUND_A", date(2024, 1, 1), 50, 25000, remaining=0)
    lot2 = _lot("FUND_A", date(2025, 1, 1), 50, 25000, remaining=0)
    txn1 = _sell_txn("FUND_A", date(2025, 6, 1), 50, 30000)  # FY 2025-26
    txn2 = _sell_txn("FUND_A", date(2026, 6, 1), 50, 35000)  # FY 2026-27
    report = compute_capital_gains([lot1, lot2], [txn1, txn2], securities, SETTINGS)
    assert len(report.fy_reports) == 2
    fys = {r.fy for r in report.fy_reports}
    assert "2025-26" in fys
    assert "2026-27" in fys


def test_no_sells_empty_report():
    securities = {"FUND_A": _security("FUND_A")}
    lot = _lot("FUND_A", date(2025, 1, 1), 100, 50000, remaining=100)  # open
    report = compute_capital_gains([lot], [], securities, SETTINGS)
    assert len(report.fy_reports) == 0
