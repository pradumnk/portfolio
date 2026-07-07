"""
Integration smoke test — builds a complete workbook from minimal synthetic data
and verifies the output file is created and has non-trivial size.
"""
import tempfile
from datetime import date
from pathlib import Path

from src.models import (
    Account, Security, Transaction, Lot, Price,
    Holding, AllocationRow, RetirementSnapshot,
)
from src.workbook.builder import build_workbook, PortfolioData


def _make_test_data() -> PortfolioData:
    accounts = {
        "MF_CAMS_01": Account(
            id="MF_CAMS_01", name="MF CAMS", type="MutualFund",
            institution="CAMS", owner="self", country="IN",
            currency="INR", liquidity="Liquid",
        ),
        "EPF_MAIN": Account(
            id="EPF_MAIN", name="EPF", type="EPF",
            institution="EPFO", owner="self", country="IN",
            currency="INR", liquidity="Retirement",
        ),
    }
    securities = {
        "FUND_A": Security(
            id="FUND_A", name="Test Fund Alpha", type="MutualFund",
            asset_class="IndiaEquity", sub_asset_class="LargeCap",
            geography="IN", employer_stock=False, liquidity="Liquid",
        ),
        "EMPLOYER_STOCK": Security(
            id="EMPLOYER_STOCK", name="Employer Co - ACME", type="EmployerStock",
            asset_class="USEquity", sub_asset_class="EmployerStock",
            geography="US", employer_stock=True, liquidity="Liquid",
        ),
    }
    transactions = [
        Transaction(
            txn_id="T1", txn_date=date(2024, 1, 1),
            account_id="MF_CAMS_01", security_id="FUND_A",
            txn_type="SIP", units=100.0, price_per_unit=10.0,
            gross_amount=-1000.0, fees=0, taxes=0,
            net_amount=-1000.0, currency="INR", fx_rate_inr=1.0,
            net_amount_inr=-1000.0, source_file="test.pdf",
        ),
        Transaction(
            txn_id="T2", txn_date=date(2024, 3, 1),
            account_id="MF_CAMS_01", security_id="FUND_A",
            txn_type="SIP", units=80.0, price_per_unit=12.5,
            gross_amount=-1000.0, fees=0, taxes=0,
            net_amount=-1000.0, currency="INR", fx_rate_inr=1.0,
            net_amount_inr=-1000.0, source_file="test.pdf",
        ),
    ]
    lots = [
        Lot(
            lot_id="L1", account_id="MF_CAMS_01", security_id="FUND_A",
            open_txn_id="T1", open_date=date(2024, 1, 1),
            open_units=100.0, remaining_units=100.0,
            open_cost_inr=1000.0, cost_per_unit_inr=10.0,
            lot_type="SIP", asset_class="IndiaEquity",
            holding_period_start=date(2024, 1, 1),
        ),
        Lot(
            lot_id="L2", account_id="MF_CAMS_01", security_id="FUND_A",
            open_txn_id="T2", open_date=date(2024, 3, 1),
            open_units=80.0, remaining_units=80.0,
            open_cost_inr=1000.0, cost_per_unit_inr=12.5,
            lot_type="SIP", asset_class="IndiaEquity",
            holding_period_start=date(2024, 3, 1),
        ),
    ]
    prices = [
        Price(
            price_date=date(2024, 6, 1), security_id="FUND_A",
            price=15.0, currency="INR",
            fx_rate_inr=1.0, price_inr=15.0, source="manual",
        ),
        Price(
            price_date=date(2024, 6, 1), security_id="EMPLOYER_STOCK",
            price=135.0, currency="USD",
            fx_rate_inr=83.5, price_inr=135.0 * 83.5, source="manual",
        ),
    ]
    holdings = [
        Holding(
            account_id="MF_CAMS_01", security_id="FUND_A",
            current_units=180.0, average_cost_inr=11.11,
            current_price_inr=15.0, current_value_inr=2700.0,
            book_cost_inr=2000.0, unrealized_gain_inr=700.0,
            asset_class="IndiaEquity", employer_stock=False, liquidity_bucket="Liquid",
        ),
    ]
    allocation = [
        AllocationRow(
            asset_class="IndiaEquity",
            current_value_inr=2700.0,
            current_weight=1.0,
            target_weight=0.40,
            drift=0.60,
            rebalance_flag=True,
        ),
    ]
    retirement_snapshots = [
        RetirementSnapshot(
            month=date(2024, 5, 1), account_id="EPF_MAIN",
            employee_contribution=1800, employer_contribution=1800,
            interest_or_returns=0, closing_balance=50000,
        ),
    ]
    tax_lots = [
        {
            "lot_id": "L1", "security_id": "FUND_A",
            "open_date": date(2024, 1, 1), "remaining_units": 100.0,
            "cost_per_unit_inr": 10.0, "book_cost_inr": 1000.0,
            "holding_months": 5, "tax_category": "STCG",
            "asset_class": "IndiaEquity",
        },
    ]
    return PortfolioData(
        accounts=accounts,
        securities=securities,
        transactions=transactions,
        lots=lots,
        prices=prices,
        holdings=holdings,
        allocation=allocation,
        retirement_snapshots=retirement_snapshots,
        tax_lots=tax_lots,
        warnings=["Test warning — synthetic data only"],
        xirr_india=0.12,
        xirr_us=0.45,
        as_of_date=date(2024, 6, 1),
        settings={"target_allocation": {"IndiaEquity": 0.4}, "telegram": {}},
    )


def test_build_workbook_smoke():
    """Workbook must be created and have non-trivial file size."""
    with tempfile.TemporaryDirectory() as tmpdir:
        output = Path(tmpdir) / "test_portfolio.xlsx"
        build_workbook(_make_test_data(), output)
        assert output.exists(), "portfolio.xlsx was not created"
        assert output.stat().st_size > 5000, "portfolio.xlsx is suspiciously small"


def test_all_17_sheets_present():
    """All expected sheets must appear in the workbook."""
    import zipfile
    expected_sheets = {
        "Dashboard", "README", "Controls",
        "Holdings", "Allocation", "Retirement",
        "History", "Benchmark",
        "ITR Schedule CG", "Tax", "Harvest Optimiser", "Income",
        "Transactions", "Lots", "Prices", "Accounts", "Securities",
    }
    with tempfile.TemporaryDirectory() as tmpdir:
        output = Path(tmpdir) / "test_portfolio.xlsx"
        build_workbook(_make_test_data(), output)
        # xlsx is a zip; sheet names are in xl/workbook.xml
        with zipfile.ZipFile(output) as zf:
            wb_xml = zf.read("xl/workbook.xml").decode()
        for sheet in expected_sheets:
            assert sheet in wb_xml, f"Sheet '{sheet}' not found in workbook"
