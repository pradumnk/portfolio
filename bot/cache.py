"""Portfolio cache — slim data for bot query commands."""
import json
import math
from datetime import date
from dataclasses import dataclass, field, asdict
from pathlib import Path

CACHE_VERSION = 2


@dataclass
class PortfolioCache:
    cache_version: int = CACHE_VERSION
    as_of_date: str = ""
    net_worth: float = 0.0
    investable: float = 0.0
    retirement: float = 0.0
    employer_stock_value: float = 0.0
    employer_stock_weight: float = 0.0
    xirr_india: float = 0.0
    xirr_us: float = 0.0
    weighted_benchmark_xirr: float = 0.0
    weighted_alpha: float = 0.0
    fund_benchmarks: list = field(default_factory=list)
    allocation: list = field(default_factory=list)
    tax_lots: list = field(default_factory=list)
    holdings_top10: list = field(default_factory=list)
    alerts: list = field(default_factory=list)
    income_summary: list = field(default_factory=list)
    capital_gains: list = field(default_factory=list)
    harvest_plan: dict = field(default_factory=dict)


def save_cache(cache: PortfolioCache, path: Path):
    data = asdict(cache)
    _clean_nans(data)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        json.dump(data, f, indent=2)


def load_cache(path: Path) -> PortfolioCache | None:
    if not path.exists():
        return None
    with open(path) as f:
        data = json.load(f)
    if data.get("cache_version") != CACHE_VERSION:
        return None
    for key in ("xirr_india", "xirr_us", "weighted_benchmark_xirr",
                "weighted_alpha", "employer_stock_weight"):
        if data.get(key) is None:
            data[key] = float("nan")
    return PortfolioCache(**data)


def build_cache(data) -> PortfolioCache:
    """Build PortfolioCache from PortfolioData."""
    liquid = sum(h.current_value_inr for h in data.holdings if h.liquidity_bucket == "Liquid")

    latest_ret = {}
    for snap in sorted(data.retirement_snapshots, key=lambda s: s.month):
        latest_ret[snap.account_id] = snap.closing_balance
    ret_total = sum(latest_ret.values()) + sum(
        h.current_value_inr for h in data.holdings if h.liquidity_bucket == "Retirement"
    )

    total = liquid + ret_total
    emp_val = sum(h.current_value_inr for h in data.holdings if h.employer_stock)
    emp_wt = emp_val / total if total else 0.0

    top10 = sorted(data.holdings, key=lambda h: -h.current_value_inr)[:10]

    rebalance = getattr(data, "rebalance", {})
    allocation = [
        {
            "asset_class": r.asset_class,
            "current_value": r.current_value_inr,
            "current_weight": r.current_weight,
            "target_weight": r.target_weight,
            "drift": r.drift,
            "rebalance_flag": r.rebalance_flag,
            "target_value": rebalance.get(r.asset_class, {}).get("target_value", 0.0),
            "rebalance_amount": rebalance.get(r.asset_class, {}).get("delta", 0.0),
        }
        for r in data.allocation
    ]

    # Income summary — aggregate by FY
    income_summary = []
    for row in getattr(data, "income_rows", []):
        found = False
        for s in income_summary:
            if s["fy"] == row.fy:
                s["total"] += row.amount
                key = {"MF Dividend": "dividends", "FD Interest": "fd_interest",
                       "Bond Coupon": "bond_coupons"}.get(row.source_type, "other")
                s[key] = s.get(key, 0) + row.amount
                found = True
                break
        if not found:
            entry = {"fy": row.fy, "total": row.amount, "dividends": 0,
                     "fd_interest": 0, "bond_coupons": 0}
            key = {"MF Dividend": "dividends", "FD Interest": "fd_interest",
                   "Bond Coupon": "bond_coupons"}.get(row.source_type, "other")
            entry[key] = row.amount
            income_summary.append(entry)

    # Capital gains
    capital_gains_list = []
    cg_report = getattr(data, "capital_gains_report", None)
    if cg_report:
        for fy_rep in cg_report.fy_reports:
            capital_gains_list.append({
                "fy": fy_rep.fy,
                "stcg_111a": sum(g.gain_loss for g in fy_rep.schedule_111a),
                "ltcg_112a": sum(g.gain_loss for g in fy_rep.schedule_112a),
                "foreign_stcg": sum(g.gain_loss for g in fy_rep.schedule_foreign_stcg),
                "foreign_ltcg": sum(g.gain_loss for g in fy_rep.schedule_foreign_ltcg),
                "net": fy_rep.net_realised,
                "exemption": fy_rep.ltcg_exemption_used,
                "net_taxable": fy_rep.net_taxable_ltcg,
            })

    # Harvest plan
    hp = getattr(data, "harvest_plan", None)
    harvest_dict = {}
    if hp:
        harvest_dict = {
            "fy": hp.fy,
            "harvestable_loss": hp.total_harvestable_loss,
            "lots_count": len(hp.recommended_sells),
            "net_taxable_after": hp.net_taxable_after_harvest,
            "action_needed": hp.realised_ltcg_so_far > 125000 and len(hp.recommended_sells) > 0,
            "exemption_remaining": hp.exemption_remaining,
            "gain_harvest_count": len(getattr(hp, "gain_harvests", [])),
            "gain_harvest_total": getattr(hp, "gain_harvest_total", 0.0),
        }

    return PortfolioCache(
        as_of_date=data.as_of_date.isoformat(),
        net_worth=total,
        investable=liquid,
        retirement=ret_total,
        employer_stock_value=emp_val,
        employer_stock_weight=emp_wt,
        xirr_india=data.xirr_india,
        xirr_us=data.xirr_us,
        weighted_benchmark_xirr=getattr(data, "weighted_benchmark_xirr", float("nan")),
        weighted_alpha=getattr(data, "weighted_alpha", float("nan")),
        fund_benchmarks=getattr(data, "fund_benchmarks", []),
        allocation=allocation,
        tax_lots=data.tax_lots,
        holdings_top10=[
            {"security_id": h.security_id, "current_value": h.current_value_inr,
             "weight": h.current_value_inr / total if total else 0}
            for h in top10
        ],
        income_summary=income_summary,
        capital_gains=capital_gains_list,
        harvest_plan=harvest_dict,
    )


def _clean_nans(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, float) and math.isnan(v):
                obj[k] = None
            elif isinstance(v, date):
                obj[k] = v.isoformat()
            elif isinstance(v, (dict, list)):
                _clean_nans(v)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            if isinstance(v, float) and math.isnan(v):
                obj[i] = None
            elif isinstance(v, date):
                obj[i] = v.isoformat()
            elif isinstance(v, (dict, list)):
                _clean_nans(v)
