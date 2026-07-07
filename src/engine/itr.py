"""ITR-ready capital gains report — per-FY realised gains by schedule.

Groups realised gains from sell transactions by:
  - Financial year (based on sell date)
  - ITR schedule (111A, 112A, foreign STCG/LTCG, debt)

Public API:
  compute_capital_gains(lots, transactions, securities, settings) -> CapitalGainsReport
"""
from datetime import date
from collections import defaultdict
from copy import deepcopy

from dateutil.relativedelta import relativedelta

from src.models import (
    Lot, Transaction, Security, GainRow,
    FYCapitalGains, CapitalGainsReport,
)

_INDIA_EQUITY = {"IndiaEquity", "DirectEquity", "Gold"}
_FOREIGN_EQUITY = {"USEquity", "EmployerStock"}
_SELL_TYPES = {"Sell", "SwitchOut", "RSUSell", "ESPPSell", "StockSell"}
_LTCG_EXEMPTION = 125000.0


def _fy_for_date(d: date) -> str:
    if d.month >= 4:
        return f"{d.year}-{str(d.year + 1)[-2:]}"
    return f"{d.year - 1}-{str(d.year)[-2:]}"


def compute_capital_gains(lots, transactions, securities, settings) -> CapitalGainsReport:
    tax_rules = settings.get("tax_rules", {})
    eq_months = tax_rules.get("equity_stcg_months", 12)
    us_months = tax_rules.get("us_equity_stcg_months", 24)
    # Note: debt_stcg_months removed — Finance Act 2023 (Sec 50AA) makes all debt MF gains STCG

    # Build sell transactions grouped by (account_id, security_id)
    sells_by_key = defaultdict(list)
    for txn in transactions:
        if txn.txn_type in _SELL_TYPES:
            sells_by_key[(txn.account_id, txn.security_id)].append(txn)

    # Replay FIFO matching against lot copies for gain computation
    lot_copies = defaultdict(list)
    for lot in sorted(lots, key=lambda l: l.open_date):
        key = (lot.account_id, lot.security_id)
        copy = deepcopy(lot)
        copy.remaining_units = lot.open_units  # reset for replay
        lot_copies[key].append(copy)

    fy_gains = defaultdict(list)  # fy -> list[GainRow]

    for key, sell_txns in sells_by_key.items():
        fifo_lots = lot_copies.get(key, [])
        for txn in sorted(sell_txns, key=lambda t: t.txn_date):
            units_to_sell = abs(txn.units)
            proceeds_per_unit = abs(txn.net_amount_inr) / abs(txn.units) if txn.units else 0

            for lot in fifo_lots:
                if lot.remaining_units <= 0 or units_to_sell <= 0:
                    continue
                sold = min(lot.remaining_units, units_to_sell)
                cost = sold * lot.cost_per_unit_inr
                proceeds = sold * proceeds_per_unit
                gain = proceeds - cost

                delta = relativedelta(txn.txn_date, lot.open_date)
                holding_months = delta.years * 12 + delta.months

                fy = _fy_for_date(txn.txn_date)
                fy_gains[fy].append(GainRow(
                    security_id=txn.security_id,
                    buy_date=lot.open_date,
                    sell_date=txn.txn_date,
                    quantity=sold,
                    cost_basis=round(cost, 2),
                    sale_proceeds=round(proceeds, 2),
                    gain_loss=round(gain, 2),
                    holding_months=holding_months,
                ))

                lot.remaining_units = round(lot.remaining_units - sold, 6)
                units_to_sell = round(units_to_sell - sold, 6)

    # Build FYCapitalGains per FY
    reports = []
    for fy in sorted(fy_gains.keys()):
        gains = fy_gains[fy]
        s_111a, s_112a, s_f_stcg, s_f_ltcg, s_debt = [], [], [], [], []

        for g in gains:
            sec = securities.get(g.security_id)
            asset_class = sec.asset_class if sec else ""

            if asset_class in _INDIA_EQUITY:
                threshold = eq_months
                if g.holding_months >= threshold:
                    s_112a.append(g)
                else:
                    s_111a.append(g)
            elif asset_class in _FOREIGN_EQUITY:
                threshold = us_months
                if g.holding_months >= threshold:
                    s_f_ltcg.append(g)
                else:
                    s_f_stcg.append(g)
            else:
                s_debt.append(g)

        total_gain = sum(g.gain_loss for g in gains if g.gain_loss > 0)
        total_loss = sum(g.gain_loss for g in gains if g.gain_loss < 0)
        net = total_gain + total_loss

        ltcg_112a_gain = sum(g.gain_loss for g in s_112a if g.gain_loss > 0)
        exemption = min(ltcg_112a_gain, _LTCG_EXEMPTION)
        net_taxable = max(0, ltcg_112a_gain - exemption)

        reports.append(FYCapitalGains(
            fy=fy,
            schedule_111a=s_111a,
            schedule_112a=s_112a,
            schedule_foreign_stcg=s_f_stcg,
            schedule_foreign_ltcg=s_f_ltcg,
            schedule_debt=s_debt,
            total_realised_gain=round(total_gain, 2),
            total_realised_loss=round(total_loss, 2),
            net_realised=round(net, 2),
            ltcg_exemption_used=round(exemption, 2),
            net_taxable_ltcg=round(net_taxable, 2),
        ))

    return CapitalGainsReport(fy_reports=reports)
