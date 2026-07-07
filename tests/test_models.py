from datetime import date
from src.models import Account, Security, Transaction, Lot, Price, Holding, AllocationRow, RetirementSnapshot


def test_transaction_net_amount_inr():
    t = Transaction(
        txn_id="T001",
        txn_date=date(2024, 1, 15),
        account_id="MF_CAMS_01",
        security_id="TATA_SMALL_CAP_G",
        txn_type="SIP",
        units=23.456,
        price_per_unit=213.22,
        gross_amount=-5000.00,
        fees=0.0,
        taxes=0.0,
        net_amount=-5000.00,
        currency="INR",
        fx_rate_inr=1.0,
        net_amount_inr=-5000.00,
        source_file="2024-01_cas.pdf",
    )
    assert t.net_amount_inr == -5000.00
    assert t.currency == "INR"
    assert t.txn_type == "SIP"


def test_lot_fields():
    lot = Lot(
        lot_id="L001",
        account_id="MF_CAMS_01",
        security_id="TATA_SMALL_CAP_G",
        open_txn_id="T001",
        open_date=date(2023, 1, 1),
        open_units=100.0,
        remaining_units=100.0,
        open_cost_inr=10000.0,
        cost_per_unit_inr=100.0,
        lot_type="SIP",
        asset_class="IndiaEquity",
    )
    assert lot.remaining_units == 100.0
    assert lot.vested_flag is None
    assert lot.grant_date is None


def test_holding_unrealized_gain():
    h = Holding(
        account_id="MF_CAMS_01",
        security_id="TATA_SMALL_CAP_G",
        current_units=100.0,
        average_cost_inr=100.0,
        current_price_inr=150.0,
        current_value_inr=15000.0,
        book_cost_inr=10000.0,
        unrealized_gain_inr=5000.0,
        asset_class="IndiaEquity",
        employer_stock=False,
        liquidity_bucket="Liquid",
    )
    assert h.unrealized_gain_inr == 5000.0
    assert h.employer_stock is False


def test_price_inr_conversion():
    p = Price(
        price_date=date(2024, 6, 1),
        security_id="EMPLOYER_STOCK",
        price=212.0,
        currency="USD",
        fx_rate_inr=83.0,
        price_inr=17596.0,
        source="manual",
    )
    assert p.price_inr == 212.0 * 83.0
    assert p.currency == "USD"


def test_allocation_row_drift():
    row = AllocationRow(
        asset_class="IndiaEquity",
        current_value_inr=400000.0,
        current_weight=0.45,
        target_weight=0.40,
        drift=0.05,
        rebalance_flag=True,
    )
    assert row.drift == 0.05
    assert row.rebalance_flag is True


def test_retirement_snapshot():
    snap = RetirementSnapshot(
        month=date(2024, 4, 1),
        account_id="EPF_MAIN",
        employee_contribution=1800.0,
        employer_contribution=1800.0,
        interest_or_returns=0.0,
        closing_balance=180000.0,
    )
    assert snap.account_id == "EPF_MAIN"
    assert snap.notes is None


def test_security_optional_fields():
    sec = Security(
        id="TATA_SMALL_CAP_G",
        name="Tata Small Cap Fund - Direct Plan - Growth",
        type="MutualFund",
        asset_class="IndiaEquity",
        sub_asset_class="SmallCap",
        geography="IN",
        employer_stock=False,
        liquidity="Liquid",
    )
    assert sec.isin is None
    assert sec.ticker is None
    assert sec.benchmark is None


# ── v3 models ──────────────────────────────────────────────────────────
from src.models import (
    FixedDeposit, Bond, IncomeRow, GainRow, FYCapitalGains,
    CapitalGainsReport, HarvestCandidate, HarvestPlan,
)


def test_fixed_deposit_creation():
    fd = FixedDeposit(
        fd_id="FD001", bank="SBI", open_date=date(2025, 1, 15),
        maturity_date=date(2026, 1, 15), principal=500000.0,
        rate=7.10, compounding="Quarterly",
    )
    assert fd.fd_id == "FD001"
    assert fd.rate == 7.10


def test_bond_creation():
    bond = Bond(
        bond_id="BOND001", name="REC_54EC", face_value=5000000.0,
        coupon_rate=5.0, coupon_frequency="Annual",
        purchase_date=date(2024, 12, 15), maturity_date=date(2029, 12, 15),
        purchase_price=5000000.0,
    )
    assert bond.bond_id == "BOND001"
    assert bond.coupon_rate == 5.0


def test_income_row_creation():
    row = IncomeRow(fy="2026-27", source_type="MF Dividend",
                    security_id="HDFC_MIDCAP_G", amount=4500.0)
    assert row.fy == "2026-27"


def test_gain_row_creation():
    row = GainRow(
        security_id="TATA_SC_G", buy_date=date(2025, 6, 15),
        sell_date=date(2027, 1, 20), quantity=100.0,
        cost_basis=50000.0, sale_proceeds=68500.0,
        gain_loss=18500.0, holding_months=19,
    )
    assert row.gain_loss == 18500.0


def test_fy_capital_gains_creation():
    fy = FYCapitalGains(
        fy="2026-27", schedule_111a=[], schedule_112a=[],
        schedule_foreign_stcg=[], schedule_foreign_ltcg=[],
        schedule_debt=[], total_realised_gain=18500.0,
        total_realised_loss=0.0, net_realised=18500.0,
        ltcg_exemption_used=0.0, net_taxable_ltcg=0.0,
    )
    assert fy.net_realised == 18500.0


def test_capital_gains_report_creation():
    report = CapitalGainsReport(fy_reports=[])
    assert report.fy_reports == []


def test_harvest_candidate_creation():
    hc = HarvestCandidate(
        security_id="HDFC_SHORT_G", account_id="MF_01",
        units_to_sell=150.0, num_lots=2,
        buy_date_oldest=date(2025, 1, 1), buy_date_newest=date(2025, 5, 1),
        holding_months=18, tax_category="LTCG",
        book_cost=150000.0, current_value=146760.0,
        net_pnl=-3240.0, exit_load_free=True,
    )
    assert hc.net_pnl == -3240.0


def test_harvest_plan_creation():
    plan = HarvestPlan(
        fy="2026-27", realised_ltcg_so_far=42000.0,
        ltcg_exemption_limit=125000.0, exemption_remaining=83000.0,
        recommended_sells=[], total_harvestable_loss=0.0,
        net_taxable_after_harvest=0.0, warnings=[],
    )
    assert plan.exemption_remaining == 83000.0


def test_security_exit_load_days_default():
    sec = Security(
        id="TEST", name="Test Fund", type="MutualFund",
        asset_class="IndiaEquity", sub_asset_class="",
        geography="IN", employer_stock=False, liquidity="Liquid",
    )
    assert sec.exit_load_days is None
