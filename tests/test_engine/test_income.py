from datetime import date
from src.engine.income import compute_income
from src.models import Transaction, FixedDeposit, Bond


def _div_txn(sec_id, txn_date, amount):
    return Transaction(
        txn_id=f"DIV_{sec_id}_{txn_date}", txn_date=txn_date,
        account_id="MF_01", security_id=sec_id, txn_type="Dividend",
        units=0, price_per_unit=0, gross_amount=amount,
        fees=0, taxes=0, net_amount=amount, currency="INR",
        fx_rate_inr=1.0, net_amount_inr=amount, source_file="cas",
    )


def test_mf_dividends_grouped_by_fy():
    txns = [
        _div_txn("HDFC_G", date(2026, 5, 10), 4500),   # FY 2026-27
        _div_txn("HDFC_G", date(2026, 8, 15), 2100),   # FY 2026-27
        _div_txn("HDFC_G", date(2026, 2, 20), 3800),   # FY 2025-26
    ]
    rows = compute_income(txns, [], [], date(2026, 12, 1))
    fy_27 = [r for r in rows if r.fy == "2026-27"]
    fy_26 = [r for r in rows if r.fy == "2025-26"]
    assert sum(r.amount for r in fy_27) == 6600
    assert sum(r.amount for r in fy_26) == 3800


def test_fd_interest_computed():
    fd = FixedDeposit("FD001", "SBI", date(2025, 4, 1), date(2026, 3, 31),
                      500000, 7.10, "Quarterly")
    rows = compute_income([], [fd], [], date(2026, 3, 31))
    fd_rows = [r for r in rows if r.source_type == "FD Interest"]
    assert len(fd_rows) >= 1
    assert fd_rows[0].amount > 0


def test_bond_coupon_computed():
    bond = Bond("B001", "REC", 5000000, 5.0, "Annual",
                date(2024, 12, 15), date(2029, 12, 15), 5000000)
    rows = compute_income([], [], [bond], date(2026, 12, 15))
    coupon_rows = [r for r in rows if r.source_type == "Bond Coupon"]
    assert len(coupon_rows) >= 1
    # 5% of 50L = 2.5L per year
    assert any(r.amount == 250000.0 for r in coupon_rows)


def test_empty_inputs():
    rows = compute_income([], [], [], date(2026, 7, 1))
    assert rows == []
