from datetime import date
from src.engine.harvester import compute_harvest_plan
from src.models import (
    Lot, Price, Security, FYCapitalGains,
    HarvestCandidate, HarvestPlan,
)


def _sec(sid, asset_class="IndiaEquity", exit_load_days=None):
    return Security(id=sid, name=sid, type="MutualFund",
                    asset_class=asset_class, sub_asset_class="",
                    geography="IN", employer_stock=False, liquidity="Liquid",
                    exit_load_days=exit_load_days)


def _lot(sid, open_date, units, cost_per_unit, account_id="MF_01"):
    return Lot(
        lot_id=f"L_{sid}_{open_date}", account_id=account_id, security_id=sid,
        open_txn_id=f"T_{sid}", open_date=open_date,
        open_units=units, remaining_units=units,
        open_cost_inr=units * cost_per_unit, cost_per_unit_inr=cost_per_unit,
        lot_type="SIP", asset_class="IndiaEquity",
    )


def _price(sid, price_val):
    return Price(date(2026, 7, 1), sid, price_val, "INR", 1.0, price_val, "api")


def _empty_fy():
    return FYCapitalGains("2026-27", [], [], [], [], [], 0, 0, 0, 0, 0)


def _fy_with_ltcg(ltcg_gain):
    return FYCapitalGains("2026-27", [], [], [], [], [],
                          ltcg_gain, 0, ltcg_gain, min(ltcg_gain, 125000), 0)


SETTINGS = {"tax_rules": {"equity_stcg_months": 12}}


def test_no_unrealised_losses():
    """All lots in profit → no harvest candidates."""
    lots = [_lot("FUND_A", date(2025, 1, 1), 100, 100)]
    prices = {"FUND_A": _price("FUND_A", 110)}  # gain
    secs = {"FUND_A": _sec("FUND_A")}
    plan = compute_harvest_plan(lots, _empty_fy(), prices, secs, SETTINGS)
    assert len(plan.recommended_sells) == 0


def test_single_lot_loss_is_candidate():
    """Single lot with loss → security is a harvest candidate."""
    lots = [_lot("FUND_A", date(2025, 1, 1), 100, 150)]  # cost 15000
    prices = {"FUND_A": _price("FUND_A", 140)}  # value 14000, loss -1000
    secs = {"FUND_A": _sec("FUND_A")}
    plan = compute_harvest_plan(lots, _fy_with_ltcg(180000), prices, secs, SETTINGS)
    assert len(plan.recommended_sells) == 1
    c = plan.recommended_sells[0]
    assert c.security_id == "FUND_A"
    assert c.units_to_sell == 100
    assert c.num_lots == 1
    assert c.net_pnl < 0


def test_fifo_net_loss_through_profitable_lot():
    """FIFO: profitable old lot + losing new lot → candidate only if net is loss."""
    lots = [
        _lot("FUND_A", date(2025, 1, 1), 100, 100),   # cost 10000, val 11000 → +1000
        _lot("FUND_A", date(2025, 9, 1), 100, 150),   # cost 15000, val 11000 → -4000
    ]
    prices = {"FUND_A": _price("FUND_A", 110)}
    secs = {"FUND_A": _sec("FUND_A")}
    plan = compute_harvest_plan(lots, _fy_with_ltcg(180000), prices, secs, SETTINGS)
    assert len(plan.recommended_sells) == 1
    c = plan.recommended_sells[0]
    # Must sell both lots (FIFO), net pnl = +1000 + (-4000) = -3000
    assert c.num_lots == 2
    assert c.net_pnl == -3000.0
    assert c.units_to_sell == 200


def test_fifo_profitable_lots_eat_loss():
    """FIFO: large profit in old lots overwhelms loss in new lot → NOT a candidate."""
    lots = [
        _lot("FUND_A", date(2024, 1, 1), 100, 50),    # cost 5000, val 11000 → +6000
        _lot("FUND_A", date(2025, 9, 1), 100, 150),   # cost 15000, val 11000 → -4000
    ]
    prices = {"FUND_A": _price("FUND_A", 110)}
    secs = {"FUND_A": _sec("FUND_A")}
    plan = compute_harvest_plan(lots, _fy_with_ltcg(180000), prices, secs, SETTINGS)
    # depth 1: +6000, depth 2: +6000-4000 = +2000 → never negative → not a candidate
    assert len(plan.recommended_sells) == 0


def test_fifo_optimal_depth():
    """FIFO: optimal depth is the one with most negative cumulative P&L."""
    lots = [
        _lot("FUND_A", date(2025, 1, 1), 100, 120),   # cost 12000, val 10000 → -2000
        _lot("FUND_A", date(2025, 4, 1), 100, 130),   # cost 13000, val 10000 → -3000
        _lot("FUND_A", date(2025, 7, 1), 100, 80),    # cost 8000,  val 10000 → +2000
    ]
    prices = {"FUND_A": _price("FUND_A", 100)}
    secs = {"FUND_A": _sec("FUND_A")}
    plan = compute_harvest_plan(lots, _fy_with_ltcg(180000), prices, secs, SETTINGS)
    c = plan.recommended_sells[0]
    # depth 1: -2000, depth 2: -5000, depth 3: -3000 → best at depth 2
    assert c.num_lots == 2
    assert c.net_pnl == -5000.0
    assert c.units_to_sell == 200


def test_exit_load_blocks_fifo_chain():
    """Exit load on a lot stops the FIFO chain — can't skip to deeper lots."""
    lots = [
        _lot("FUND_A", date(2025, 1, 1), 100, 120),   # 18 months held, past exit load
        _lot("FUND_A", date(2026, 6, 1), 100, 130),   # 1 month held, within exit load
    ]
    prices = {"FUND_A": _price("FUND_A", 100)}
    secs = {"FUND_A": _sec("FUND_A", exit_load_days=365)}  # 1-year exit load
    plan = compute_harvest_plan(lots, _fy_with_ltcg(180000), prices, secs, SETTINGS)
    # Lot 1 is past exit load (18 months > 365 days), depth 1: -2000
    # Lot 2 is within exit load (1 month < 365 days), chain stops
    assert len(plan.recommended_sells) == 1
    c = plan.recommended_sells[0]
    assert c.num_lots == 1
    assert c.net_pnl == -2000.0


def test_exit_load_blocks_at_first_lot():
    """If the oldest lot is within exit load, entire security is skipped."""
    lots = [_lot("FUND_A", date(2026, 6, 1), 100, 150)]  # 1 month held
    prices = {"FUND_A": _price("FUND_A", 140)}
    secs = {"FUND_A": _sec("FUND_A", exit_load_days=365)}
    plan = compute_harvest_plan(lots, _fy_with_ltcg(180000), prices, secs, SETTINGS)
    assert len(plan.recommended_sells) == 0


def test_multiple_securities_sorted_by_biggest_loss():
    """Multiple securities → sorted by biggest net loss first."""
    lots = [
        _lot("FUND_A", date(2025, 1, 1), 100, 150),   # loss -1000
        _lot("FUND_B", date(2025, 1, 1), 100, 200),   # loss -5000
    ]
    prices = {
        "FUND_A": _price("FUND_A", 140),
        "FUND_B": _price("FUND_B", 150),
    }
    secs = {"FUND_A": _sec("FUND_A"), "FUND_B": _sec("FUND_B")}
    plan = compute_harvest_plan(lots, _fy_with_ltcg(180000), prices, secs, SETTINGS)
    assert len(plan.recommended_sells) == 2
    # FUND_B has bigger loss (-5000) → comes first
    assert plan.recommended_sells[0].security_id == "FUND_B"
    assert plan.recommended_sells[1].security_id == "FUND_A"


def test_greedy_stops_when_offset_sufficient():
    """Greedy selection stops once cumulative loss >= taxable LTCG."""
    lots = [
        _lot("FUND_A", date(2025, 1, 1), 100, 200),   # loss -5000
        _lot("FUND_B", date(2025, 1, 1), 100, 300),   # loss -15000
    ]
    prices = {
        "FUND_A": _price("FUND_A", 150),
        "FUND_B": _price("FUND_B", 150),
    }
    secs = {"FUND_A": _sec("FUND_A"), "FUND_B": _sec("FUND_B")}
    # taxable = 130000 - 125000 = 5000
    plan = compute_harvest_plan(lots, _fy_with_ltcg(130000), prices, secs, SETTINGS)
    # FUND_B has -15000 loss → picked first, 15000 >= 5000 → stop
    assert len(plan.recommended_sells) == 1
    assert plan.recommended_sells[0].security_id == "FUND_B"


def test_proactive_under_exemption():
    """Under exemption → show top 5 candidates as proactive, action_needed=False."""
    lots = [_lot("FUND_A", date(2025, 1, 1), 100, 200)]
    prices = {"FUND_A": _price("FUND_A", 190)}
    secs = {"FUND_A": _sec("FUND_A")}
    plan = compute_harvest_plan(lots, _fy_with_ltcg(50000), prices, secs, SETTINGS)
    assert plan.exemption_remaining == 75000.0
    assert len(plan.recommended_sells) == 1  # proactive


def test_debt_always_stcg_in_harvest():
    """Debt lots always classified as STCG regardless of holding period."""
    lots = [_lot("DEBT_A", date(2020, 1, 1), 100, 200)]  # 6+ years held
    prices = {"DEBT_A": _price("DEBT_A", 190)}
    secs = {"DEBT_A": _sec("DEBT_A", asset_class="Debt")}
    plan = compute_harvest_plan(lots, _fy_with_ltcg(180000), prices, secs, SETTINGS)
    assert len(plan.recommended_sells) == 1
    assert plan.recommended_sells[0].tax_category == "STCG"


def test_candidate_fields():
    """Verify all HarvestCandidate fields are correctly populated."""
    lots = [
        _lot("FUND_A", date(2025, 1, 15), 50, 200),   # oldest
        _lot("FUND_A", date(2025, 6, 15), 50, 180),   # newest
    ]
    prices = {"FUND_A": _price("FUND_A", 170)}
    secs = {"FUND_A": _sec("FUND_A")}
    plan = compute_harvest_plan(lots, _fy_with_ltcg(180000), prices, secs, SETTINGS)
    c = plan.recommended_sells[0]
    assert c.security_id == "FUND_A"
    assert c.account_id == "MF_01"
    assert c.buy_date_oldest == date(2025, 1, 15)
    assert c.buy_date_newest == date(2025, 6, 15)
    assert c.num_lots == 2
    assert c.exit_load_free is True
    # cost: 50*200 + 50*180 = 19000, value: 100*170 = 17000, pnl = -2000
    assert c.book_cost == 19000.0
    assert c.current_value == 17000.0
    assert c.net_pnl == -2000.0


# ── Gain Harvesting (LTCG Exemption Utilisation) ──────────────────

def test_gain_harvest_basic():
    """LTCG lot in profit with exemption remaining → gain harvest candidate."""
    lots = [_lot("FUND_A", date(2025, 1, 1), 100, 100)]  # 18 months → LTCG
    prices = {"FUND_A": _price("FUND_A", 120)}  # value 12000, gain +2000
    secs = {"FUND_A": _sec("FUND_A")}
    plan = compute_harvest_plan(lots, _empty_fy(), prices, secs, SETTINGS)
    assert len(plan.gain_harvests) == 1
    c = plan.gain_harvests[0]
    assert c.security_id == "FUND_A"
    assert c.net_pnl == 2000.0
    assert c.tax_category == "LTCG"
    assert plan.gain_harvest_total == 2000.0


def test_gain_harvest_no_exemption():
    """Exemption fully used → no gain harvest candidates."""
    lots = [_lot("FUND_A", date(2025, 1, 1), 100, 100)]
    prices = {"FUND_A": _price("FUND_A", 120)}
    secs = {"FUND_A": _sec("FUND_A")}
    plan = compute_harvest_plan(lots, _fy_with_ltcg(200000), prices, secs, SETTINGS)
    # exemption_remaining = max(0, 125000 - 200000) = 0
    assert len(plan.gain_harvests) == 0


def test_gain_harvest_stops_at_stcg_lot():
    """FIFO: gain harvest stops at first STCG lot."""
    lots = [
        _lot("FUND_A", date(2025, 1, 1), 100, 100),   # 18m → LTCG, gain +2000
        _lot("FUND_A", date(2026, 3, 1), 100, 100),    # 4m → STCG, gain +2000
    ]
    prices = {"FUND_A": _price("FUND_A", 120)}
    secs = {"FUND_A": _sec("FUND_A")}
    plan = compute_harvest_plan(lots, _empty_fy(), prices, secs, SETTINGS)
    assert len(plan.gain_harvests) == 1
    c = plan.gain_harvests[0]
    assert c.num_lots == 1  # only the LTCG lot
    assert c.net_pnl == 2000.0


def test_gain_harvest_debt_excluded():
    """Debt is always STCG → never a gain harvest candidate."""
    lots = [_lot("DEBT_A", date(2020, 1, 1), 100, 100)]  # 6+ years
    prices = {"DEBT_A": _price("DEBT_A", 120)}
    secs = {"DEBT_A": _sec("DEBT_A", asset_class="Debt")}
    plan = compute_harvest_plan(lots, _empty_fy(), prices, secs, SETTINGS)
    assert len(plan.gain_harvests) == 0


def test_gain_harvest_exit_load_blocks():
    """Exit load on LTCG lot blocks gain harvest."""
    lots = [_lot("FUND_A", date(2025, 1, 1), 100, 100)]
    prices = {"FUND_A": _price("FUND_A", 120)}
    secs = {"FUND_A": _sec("FUND_A", exit_load_days=730)}  # 2yr exit load
    plan = compute_harvest_plan(lots, _empty_fy(), prices, secs, SETTINGS)
    assert len(plan.gain_harvests) == 0  # 18m < 730 days


def test_gain_harvest_sorted_smallest_first():
    """Gain candidates sorted by smallest gain first for precise utilisation."""
    lots = [
        _lot("FUND_A", date(2025, 1, 1), 100, 100),   # gain +5000
        _lot("FUND_B", date(2025, 1, 1), 100, 100),   # gain +2000
    ]
    prices = {
        "FUND_A": _price("FUND_A", 150),
        "FUND_B": _price("FUND_B", 120),
    }
    secs = {"FUND_A": _sec("FUND_A"), "FUND_B": _sec("FUND_B")}
    plan = compute_harvest_plan(lots, _empty_fy(), prices, secs, SETTINGS)
    assert len(plan.gain_harvests) == 2
    assert plan.gain_harvests[0].security_id == "FUND_B"  # smaller gain first
    assert plan.gain_harvests[1].security_id == "FUND_A"


def test_gain_harvest_greedy_caps_at_exemption():
    """Greedy selection stops once cumulative gain >= exemption_remaining."""
    lots = [
        _lot("FUND_A", date(2025, 1, 1), 1000, 100),   # gain 50000
        _lot("FUND_B", date(2025, 1, 1), 1000, 100),   # gain 100000
    ]
    prices = {
        "FUND_A": _price("FUND_A", 150),
        "FUND_B": _price("FUND_B", 200),
    }
    secs = {"FUND_A": _sec("FUND_A"), "FUND_B": _sec("FUND_B")}
    # exemption_remaining = 125000 - 50000 = 75000
    plan = compute_harvest_plan(lots, _fy_with_ltcg(50000), prices, secs, SETTINGS)
    # FUND_A gain 50000 (picked first, smallest), then FUND_B gain 100000
    # After FUND_A: 50000 < 75000 → pick FUND_B: 150000 >= 75000 → stop
    assert len(plan.gain_harvests) == 2


def test_gain_harvest_loss_lots_not_included():
    """Lots with unrealised loss should not produce gain harvest candidates."""
    lots = [_lot("FUND_A", date(2025, 1, 1), 100, 200)]  # LTCG, loss -5000
    prices = {"FUND_A": _price("FUND_A", 150)}
    secs = {"FUND_A": _sec("FUND_A")}
    plan = compute_harvest_plan(lots, _empty_fy(), prices, secs, SETTINGS)
    assert len(plan.gain_harvests) == 0


def test_gain_harvest_optimal_depth():
    """FIFO: find depth with most positive cumulative P&L for gain harvest."""
    lots = [
        _lot("FUND_A", date(2025, 1, 1), 100, 80),    # LTCG, gain +2000
        _lot("FUND_A", date(2025, 3, 1), 100, 120),   # LTCG, loss -2000
        _lot("FUND_A", date(2025, 5, 1), 100, 90),    # LTCG, gain +1000
    ]
    prices = {"FUND_A": _price("FUND_A", 100)}
    secs = {"FUND_A": _sec("FUND_A")}
    plan = compute_harvest_plan(lots, _empty_fy(), prices, secs, SETTINGS)
    assert len(plan.gain_harvests) == 1
    c = plan.gain_harvests[0]
    # depth 1: +2000, depth 2: 0, depth 3: +1000 → best at depth 1
    assert c.num_lots == 1
    assert c.net_pnl == 2000.0
