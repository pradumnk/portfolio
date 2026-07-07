"""Compute non-capital-gains income by financial year.

Sources: MF dividends (from transactions), FD interest (computed),
bond coupons (computed).

Public API:
  compute_income(transactions, fixed_deposits, bonds, as_of_date) -> list[IncomeRow]
"""
from datetime import date
from collections import defaultdict

from src.models import IncomeRow


def _fy_for_date(d: date) -> str:
    """Return FY string for a date. FY starts 1-Apr."""
    if d.month >= 4:
        return f"{d.year}-{str(d.year + 1)[-2:]}"
    return f"{d.year - 1}-{str(d.year)[-2:]}"


def _fy_end(fy: str) -> date:
    year = int(fy.split("-")[0]) + 1
    return date(year, 3, 31)


def compute_income(transactions, fixed_deposits, bonds, as_of_date) -> list:
    rows = []

    # MF Dividends — group by (security_id, FY)
    div_map = defaultdict(float)
    for txn in transactions:
        if txn.txn_type == "Dividend":
            fy = _fy_for_date(txn.txn_date)
            div_map[(fy, txn.security_id)] += abs(txn.net_amount_inr)
    for (fy, sec_id), amount in sorted(div_map.items()):
        rows.append(IncomeRow(fy=fy, source_type="MF Dividend",
                              security_id=sec_id, amount=round(amount, 2)))

    # FD Interest — compute per FY from open_date to min(maturity, as_of)
    for fd in fixed_deposits:
        rate = fd.rate / 100.0
        end = min(fd.maturity_date, as_of_date)
        if end <= fd.open_date:
            continue
        # Compute total interest earned and attribute to FYs
        current = fd.open_date
        while current < end:
            fy = _fy_for_date(current)
            fy_e = min(_fy_end(fy), end)
            days_in_fy = (fy_e - current).days
            total_days = (end - fd.open_date).days
            if total_days > 0:
                total_interest = fd.principal * ((1 + rate) ** ((end - fd.open_date).days / 365.25) - 1)
                fy_interest = total_interest * (days_in_fy / total_days)
                if fy_interest > 0:
                    rows.append(IncomeRow(fy=fy, source_type="FD Interest",
                                          security_id=fd.fd_id,
                                          amount=round(fy_interest, 2)))
            current = date(int(fy.split("-")[0]) + 1, 4, 1)  # next FY start

    # Bond Coupons — fixed annual/semi-annual payments
    for bond in bonds:
        payments_per_year = 2 if bond.coupon_frequency == "SemiAnnual" else 1
        coupon_per_payment = bond.face_value * (bond.coupon_rate / 100.0) / payments_per_year
        # Generate coupon dates from purchase to min(maturity, as_of)
        end = min(bond.maturity_date, as_of_date)
        interval_months = 12 // payments_per_year
        from dateutil.relativedelta import relativedelta
        coupon_date = bond.purchase_date + relativedelta(months=interval_months)
        while coupon_date <= end:
            fy = _fy_for_date(coupon_date)
            rows.append(IncomeRow(fy=fy, source_type="Bond Coupon",
                                  security_id=bond.bond_id,
                                  amount=coupon_per_payment))
            coupon_date = coupon_date + relativedelta(months=interval_months)

    return sorted(rows, key=lambda r: (r.fy, r.source_type, r.security_id), reverse=True)
