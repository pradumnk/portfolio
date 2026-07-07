"""Tax harvesting optimiser — FIFO-aware security-level recommendations.

India mandates FIFO (First In, First Out) for MF redemptions and stock sales.
You cannot cherry-pick lots — the oldest units are sold first. This harvester
respects FIFO by analysing each security's lots in date order and finding the
optimal sell depth.

Two modes:
  A. Loss harvesting — find depth with most negative cum_pnl to offset gains
  B. Gain harvesting — find depth with most positive cum_pnl (LTCG only) to
     utilise the ₹1.25L exemption via sell & rebuy (no wash sale in India)

Algorithm:
  1. Assess: compute taxable LTCG (realised - 1.25L exemption)
  2. Group: open lots by (account_id, security_id), sorted FIFO
  3. Walk: progressive cumulative P&L per security; stop if exit load blocks
  4. Find: optimal depth (most negative cum_pnl) per security — loss harvest
  5. Select: greedily pick securities with biggest losses until offset >= taxable
  6. Report: net taxable after harvest
  7. Gain harvest: walk LTCG lots only (stop at STCG), find most positive depth,
     select smallest gains first until cumulative ≈ exemption_remaining

Public API:
  compute_harvest_plan(open_lots, fy_capital_gains, prices, securities, settings) -> HarvestPlan
"""
from collections import defaultdict
from datetime import date

from dateutil.relativedelta import relativedelta

from src.models import (
    Lot, Price, Security, FYCapitalGains,
    HarvestCandidate, HarvestPlan,
)

_INDIA_EQUITY = {"IndiaEquity", "DirectEquity", "Gold"}
_FOREIGN_EQUITY = {"USEquity", "EmployerStock"}
_LTCG_EXEMPTION = 125000.0


def _fy_for_date(d: date) -> str:
    if d.month >= 4:
        return f"{d.year}-{str(d.year + 1)[-2:]}"
    return f"{d.year - 1}-{str(d.year)[-2:]}"


def _tax_cat(asset_class: str, holding_months: int, eq_months: int, tax_rules: dict) -> str:
    if asset_class == "Debt":
        return "STCG"
    elif asset_class in _INDIA_EQUITY:
        return "LTCG" if holding_months >= eq_months else "STCG"
    elif asset_class in _FOREIGN_EQUITY:
        us_months = tax_rules.get("us_equity_stcg_months", 24)
        return "LTCG" if holding_months >= us_months else "STCG"
    else:
        return "LTCG" if holding_months >= eq_months else "STCG"


def compute_harvest_plan(
    open_lots: list,
    fy_capital_gains: FYCapitalGains,
    prices: dict,
    securities: dict,
    settings: dict,
) -> HarvestPlan:
    today = date.today()
    tax_rules = settings.get("tax_rules", {})
    eq_months = tax_rules.get("equity_stcg_months", 12)

    # Step 1: Assess
    realised_ltcg = fy_capital_gains.total_realised_gain if fy_capital_gains else 0.0
    exemption_remaining = max(0, _LTCG_EXEMPTION - realised_ltcg)
    taxable = max(0, realised_ltcg - _LTCG_EXEMPTION)

    fy = fy_capital_gains.fy if fy_capital_gains else _fy_for_date(today)

    # Step 2: Group lots by (account_id, security_id), sorted FIFO
    groups = defaultdict(list)
    for lot in open_lots:
        if lot.remaining_units <= 0:
            continue
        groups[(lot.account_id, lot.security_id)].append(lot)

    for key in groups:
        groups[key].sort(key=lambda l: l.open_date)

    # Step 3+4: FIFO walk per security, find optimal depth
    candidates = []
    warnings = []

    for (account_id, security_id), lots in groups.items():
        price_obj = prices.get(security_id)
        if not price_obj:
            continue

        sec = securities.get(security_id)
        asset_class = sec.asset_class if sec else lots[0].asset_class

        # Walk FIFO, computing progressive cumulative P&L
        cum_pnl = 0.0
        cum_units = 0.0
        cum_book = 0.0
        cum_value = 0.0
        best_depth = 0
        best_pnl = 0.0
        best_units = 0.0
        best_book = 0.0
        best_value = 0.0
        best_newest_date = lots[0].open_date
        any_stcg = False
        depth = 0

        for lot in lots:
            # Exit load check — if this lot is within exit load, stop the chain
            exit_days = sec.exit_load_days if sec else None
            days_held = (today - lot.open_date).days
            if exit_days is not None and days_held < exit_days:
                break  # FIFO: can't skip this lot to reach deeper ones

            lot_value = lot.remaining_units * price_obj.price_inr
            lot_cost = lot.remaining_units * lot.cost_per_unit_inr
            lot_pnl = lot_value - lot_cost

            cum_pnl += lot_pnl
            cum_units += lot.remaining_units
            cum_book += lot_cost
            cum_value += lot_value
            depth += 1

            # Track tax category
            delta = relativedelta(today, lot.open_date)
            holding = delta.years * 12 + delta.months
            cat = _tax_cat(asset_class, holding, eq_months, tax_rules)
            if cat == "STCG":
                any_stcg = True

            # Track the depth with the most negative cumulative P&L
            if cum_pnl < best_pnl:
                best_pnl = cum_pnl
                best_depth = depth
                best_units = cum_units
                best_book = cum_book
                best_value = cum_value
                best_newest_date = lot.open_date

        if best_pnl >= 0 or best_depth == 0:
            continue  # no FIFO depth produces a net loss

        oldest_lot = lots[0]
        oldest_delta = relativedelta(today, oldest_lot.open_date)
        oldest_holding = oldest_delta.years * 12 + oldest_delta.months

        candidate = HarvestCandidate(
            security_id=security_id,
            account_id=account_id,
            units_to_sell=round(best_units, 6),
            num_lots=best_depth,
            buy_date_oldest=oldest_lot.open_date,
            buy_date_newest=best_newest_date,
            holding_months=oldest_holding,
            tax_category="STCG" if any_stcg else "LTCG",
            book_cost=round(best_book, 2),
            current_value=round(best_value, 2),
            net_pnl=round(best_pnl, 2),
            exit_load_free=True,
        )
        candidates.append(candidate)

    # Step 5: Sort by biggest loss first, then LTCG preferred
    candidates.sort(key=lambda c: (c.net_pnl, 0 if c.tax_category == "LTCG" else 1))

    # Greedy selection
    selected = []
    cumulative_loss = 0.0

    if taxable > 0:
        for c in candidates:
            selected.append(c)
            cumulative_loss += abs(c.net_pnl)
            if cumulative_loss >= taxable:
                break
    else:
        # Under exemption — show top candidates as proactive recommendations
        selected = candidates[:5]
        cumulative_loss = sum(abs(c.net_pnl) for c in selected)
        if not candidates:
            warnings.append("No harvest candidates — no unrealised losses")

    total_loss = sum(c.net_pnl for c in candidates)

    # Step 6: Outcome
    net_taxable_after = max(0, taxable - cumulative_loss)

    # ── Gain Harvesting: LTCG exemption utilisation ──────────────────
    # If exemption_remaining > 0, find LTCG lots with unrealised gains
    # that can be sold & rebought to book gains tax-free (no wash sale
    # rule in India). Walk FIFO, stop at first STCG lot (can't skip it).
    gain_candidates = []

    if exemption_remaining > 0:
        for (account_id, security_id), lots in groups.items():
            price_obj = prices.get(security_id)
            if not price_obj:
                continue

            sec = securities.get(security_id)
            asset_class = sec.asset_class if sec else lots[0].asset_class

            # Debt is always STCG — no LTCG exemption possible
            if asset_class == "Debt":
                continue

            cum_pnl = 0.0
            cum_units = 0.0
            cum_book = 0.0
            cum_value = 0.0
            best_depth = 0
            best_pnl = 0.0
            best_units = 0.0
            best_book = 0.0
            best_value = 0.0
            best_newest_date = lots[0].open_date
            depth = 0

            for lot in lots:
                # Exit load check
                exit_days = sec.exit_load_days if sec else None
                days_held = (today - lot.open_date).days
                if exit_days is not None and days_held < exit_days:
                    break

                # Tax category — stop at first STCG lot (can't skip in FIFO)
                delta = relativedelta(today, lot.open_date)
                holding = delta.years * 12 + delta.months
                cat = _tax_cat(asset_class, holding, eq_months, tax_rules)
                if cat == "STCG":
                    break  # FIFO: can't skip STCG to reach deeper LTCG lots

                lot_value = lot.remaining_units * price_obj.price_inr
                lot_cost = lot.remaining_units * lot.cost_per_unit_inr
                lot_pnl = lot_value - lot_cost

                cum_pnl += lot_pnl
                cum_units += lot.remaining_units
                cum_book += lot_cost
                cum_value += lot_value
                depth += 1

                # Track depth with most positive cumulative P&L
                if cum_pnl > best_pnl:
                    best_pnl = cum_pnl
                    best_depth = depth
                    best_units = cum_units
                    best_book = cum_book
                    best_value = cum_value
                    best_newest_date = lot.open_date

            if best_pnl <= 0 or best_depth == 0:
                continue

            oldest_lot = lots[0]
            oldest_delta = relativedelta(today, oldest_lot.open_date)
            oldest_holding = oldest_delta.years * 12 + oldest_delta.months

            gain_candidates.append(HarvestCandidate(
                security_id=security_id,
                account_id=account_id,
                units_to_sell=round(best_units, 6),
                num_lots=best_depth,
                buy_date_oldest=oldest_lot.open_date,
                buy_date_newest=best_newest_date,
                holding_months=oldest_holding,
                tax_category="LTCG",
                book_cost=round(best_book, 2),
                current_value=round(best_value, 2),
                net_pnl=round(best_pnl, 2),
                exit_load_free=True,
            ))

    # Sort by smallest gain first — precise utilisation without overshooting
    gain_candidates.sort(key=lambda c: c.net_pnl)

    # Greedily select until cumulative gain ≈ exemption_remaining
    gain_selected = []
    gain_total = 0.0
    for c in gain_candidates:
        if gain_total >= exemption_remaining:
            break
        gain_selected.append(c)
        gain_total += c.net_pnl

    return HarvestPlan(
        fy=fy,
        realised_ltcg_so_far=realised_ltcg,
        ltcg_exemption_limit=_LTCG_EXEMPTION,
        exemption_remaining=exemption_remaining,
        recommended_sells=selected,
        total_harvestable_loss=round(total_loss, 2),
        net_taxable_after_harvest=round(net_taxable_after, 2),
        warnings=warnings,
        gain_harvests=gain_selected,
        gain_harvest_total=round(gain_total, 2),
    )
