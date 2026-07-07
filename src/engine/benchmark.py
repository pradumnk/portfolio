"""
benchmark.py — Per-fund XIRR and benchmark comparison.

Public API:
  compute_fund_xirrs(transactions, holdings, securities, as_of_date) -> dict
  compute_benchmark_xirr(fund_cashflows, benchmark_prices, current_date) -> float | None
  compute_fund_benchmarks(transactions, holdings, securities, benchmarks_dir, as_of_date) -> list
  compute_weighted_benchmark(fund_benchmarks, holdings) -> float
"""
import math
from datetime import date

from src.models import Transaction, Holding, Security, BenchmarkPrice
from src.engine.xirr import compute_xirr
from src.parsers.benchmark_parser import parse_benchmark


def compute_fund_xirrs(
    transactions: list[Transaction],
    holdings: list[Holding],
    securities: dict[str, Security],
    as_of_date: date,
) -> dict[str, float]:
    """Per-fund XIRR. Returns {security_id: xirr} for Liquid funds only."""
    cf_by_sec: dict[str, list] = {}
    for t in transactions:
        sec = securities.get(t.security_id)
        if not sec or sec.liquidity != "Liquid":
            continue
        cf_by_sec.setdefault(t.security_id, []).append((t.txn_date, t.net_amount_inr))

    val_by_sec: dict[str, float] = {}
    for h in holdings:
        if h.liquidity_bucket == "Liquid":
            val_by_sec[h.security_id] = val_by_sec.get(h.security_id, 0) + h.current_value_inr

    result = {}
    for sec_id, cfs in cf_by_sec.items():
        current_val = val_by_sec.get(sec_id, 0.0)
        result[sec_id] = compute_xirr(cfs + [(as_of_date, current_val)])
    return result


def compute_benchmark_xirr(
    fund_cashflows: list[tuple[date, float]],
    benchmark_prices: list[BenchmarkPrice],
    current_date: date,
) -> float | None:
    """Mirror fund cashflows against benchmark index. Returns XIRR or None."""
    if not fund_cashflows or not benchmark_prices:
        return None

    price_map = {bp.date: bp.close_value for bp in benchmark_prices}
    sorted_dates = sorted(price_map.keys())
    latest_price = benchmark_prices[-1].close_value

    def _nearest_price(d: date) -> float | None:
        prev = None
        for sd in sorted_dates:
            if sd <= d:
                prev = sd
            else:
                break
        return price_map[prev] if prev else None

    units = 0.0
    bm_cfs = []

    for cf_date, cf_amount in sorted(fund_cashflows, key=lambda x: x[0]):
        price = _nearest_price(cf_date)
        if price is None:
            continue
        if cf_amount < 0:
            units += abs(cf_amount) / price
        elif cf_amount > 0:
            units -= cf_amount / price
        bm_cfs.append((cf_date, cf_amount))

    if not bm_cfs or units <= 0:
        return None

    bm_cfs.append((current_date, units * latest_price))
    return compute_xirr(bm_cfs)


def compute_fund_benchmarks(
    transactions: list[Transaction],
    holdings: list[Holding],
    securities: dict[str, Security],
    benchmarks_dir: str,
    as_of_date: date,
) -> list[dict]:
    """Per-fund benchmark comparison. Returns list of dicts with alpha."""
    fund_xirrs = compute_fund_xirrs(transactions, holdings, securities, as_of_date)

    cf_by_sec: dict[str, list] = {}
    for t in transactions:
        sec = securities.get(t.security_id)
        if not sec or sec.liquidity != "Liquid":
            continue
        cf_by_sec.setdefault(t.security_id, []).append((t.txn_date, t.net_amount_inr))

    bm_cache: dict[str, list[BenchmarkPrice]] = {}
    results = []

    for sec_id, sec in securities.items():
        if not sec.benchmark or sec_id not in fund_xirrs:
            continue

        if sec.benchmark not in bm_cache:
            bm_cache[sec.benchmark] = parse_benchmark(sec.benchmark, benchmarks_dir)

        bm_prices = bm_cache[sec.benchmark]
        if not bm_prices:
            continue

        fund_xirr = fund_xirrs[sec_id]
        bm_xirr = compute_benchmark_xirr(cf_by_sec.get(sec_id, []), bm_prices, as_of_date)

        if bm_xirr is None:
            continue

        alpha = fund_xirr - bm_xirr if not (math.isnan(fund_xirr) or math.isnan(bm_xirr)) else float("nan")

        results.append({
            "security_id": sec_id,
            "fund_xirr": fund_xirr,
            "benchmark_name": sec.benchmark,
            "benchmark_xirr": bm_xirr,
            "alpha": alpha,
        })

    return results


def compute_weighted_benchmark(fund_benchmarks: list[dict], holdings: list[Holding]) -> float:
    """Value-weighted average benchmark XIRR across benchmarked funds."""
    val_by_sec: dict[str, float] = {}
    for h in holdings:
        if h.liquidity_bucket == "Liquid":
            val_by_sec[h.security_id] = val_by_sec.get(h.security_id, 0) + h.current_value_inr

    total_w = 0.0
    weighted_sum = 0.0

    for fb in fund_benchmarks:
        bm = fb["benchmark_xirr"]
        if math.isnan(bm):
            continue
        val = val_by_sec.get(fb["security_id"], 0.0)
        weighted_sum += bm * val
        total_w += val

    return weighted_sum / total_w if total_w else float("nan")
