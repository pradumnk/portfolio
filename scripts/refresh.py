#!/usr/bin/env python3
"""
scripts/refresh.py — End-to-end portfolio refresh.

Usage:
  python scripts/refresh.py                # full refresh, skips Telegram (not configured)
  python scripts/refresh.py --refresh-nav  # bust NAV cache, re-fetch all NAVs from mfapi.in

Data inputs read from data/raw/:
  cas/   *.xlsx  — MFCentral CAS XLSX (priority if any .xlsx present)
  cas/   *.pdf   — CAS PDF from CAMS/KFintech (used only when no .xlsx found)
  rsu/   *.csv   — RSU export from broker
  espp/  *.csv   — ESPP export from broker
  epf/   *.csv   — EPF passbook (manual CSV)
  nps/   *.csv   — NPS statement (manual CSV)

Output:
  portfolio.xlsx in the project root
"""
import math
import sys
import argparse
import subprocess
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.config_loader import load_accounts, load_securities, load_settings
from src.parsers.cas_parser import parse_cas_text
from src.parsers.cas_xlsx_parser import parse_cas_xlsx
from src.parsers.rsu_parser import parse_rsu_csv
from src.parsers.espp_parser import parse_espp_csv
from src.parsers.retirement_parser import parse_epf_csv, parse_nps_csv
from src.engine.lot_engine import build_lots
from src.engine.prices import fetch_nav, fetch_stock_price, fetch_nse_stock_price, manual_price, clear_nav_cache
from src.engine.holdings import compute_holdings
from src.engine.allocation import compute_allocation, compute_rebalance
from src.engine.xirr import compute_xirr
from src.engine.tax import classify_lots
from src.parsers.kite_parser import parse_kite_csv, parse_corporate_actions_csv, apply_corporate_actions, discover_securities
from src.parsers.ppf_parser import parse_ppf_csv
from src.parsers.fd_parser import parse_fd_csv, compute_fd_current_value
from src.parsers.bond_parser import parse_bond_csv
from src.engine.income import compute_income
from src.engine.itr import compute_capital_gains
from src.engine.harvester import compute_harvest_plan
from src.engine.benchmark import compute_fund_xirrs, compute_fund_benchmarks, compute_weighted_benchmark
from src.validator import validate
from src.engine.history import read_history, append_snapshot
from src.workbook.builder import build_workbook, PortfolioData

DATA_RAW        = ROOT / "data" / "raw"
OUTPUT_PATH     = ROOT / "portfolio.xlsx"
HISTORY_PATH    = ROOT / "data" / "history.csv"
BENCHMARKS_DIR  = str(DATA_RAW / "benchmarks")


def _fx_map(settings: dict) -> dict:
    return {
        datetime.strptime(k, "%Y-%m-%d").date(): v
        for k, v in settings.get("fx_rates", {}).items()
    }


def run_refresh(refresh_nav=False) -> PortfolioData:
    """Run full portfolio refresh pipeline. Returns PortfolioData."""
    today = date.today()
    print(f"[INFO] Portfolio refresh — {today}\n")

    accounts   = load_accounts()
    securities = load_securities()
    settings   = load_settings()

    if refresh_nav:
        clear_nav_cache()
        print("[INFO] NAV cache cleared.\n")

    all_transactions = []
    all_retirement   = []

    # ── CAS files (Mutual Funds) — XLSX takes priority over PDF ─────────
    cas_dir   = DATA_RAW / "cas"
    xlsx_files = sorted(cas_dir.glob("*.xlsx"))
    pdf_files  = sorted(cas_dir.glob("*.pdf"))

    if xlsx_files:
        for xlsx in xlsx_files:
            try:
                txns = parse_cas_xlsx(xlsx, "MF_CAMS_01", securities)
                print(f"  CAS {xlsx.name}: {len(txns)} transactions")
                all_transactions.extend(txns)
            except Exception as e:
                print(f"  [WARN] Error parsing {xlsx.name}: {e}")
        if pdf_files:
            print(f"  [INFO] {len(pdf_files)} PDF(s) in cas/ ignored — XLSX present")
    else:
        for pdf in pdf_files:
            try:
                result = subprocess.run(
                    ["pdftotext", "-layout", str(pdf), "-"],
                    capture_output=True, text=True, check=True,
                )
                txns = parse_cas_text(result.stdout, "MF_CAMS_01", securities, pdf.name)
                print(f"  CAS {pdf.name}: {len(txns)} transactions")
                all_transactions.extend(txns)
            except FileNotFoundError:
                print("  [WARN] pdftotext not found — install with: sudo apt install poppler-utils")
            except subprocess.CalledProcessError as e:
                print(f"  [WARN] pdftotext failed for {pdf.name}: {e}")
            except Exception as e:
                print(f"  [WARN] Error parsing {pdf.name}: {e}")

    # ── RSU CSVs ─────────────────────────────────────────────────────────
    fx = _fx_map(settings)
    rsu_sec = next((s for s in securities.values() if s.type == "EmployerStock"), None)

    for csv_path in sorted((DATA_RAW / "rsu").glob("*.csv")):
        if rsu_sec:
            txns = parse_rsu_csv(csv_path, "RSU_BROKER_01", rsu_sec.id, fx)
            print(f"  RSU  {csv_path.name}: {len(txns)} transactions")
            all_transactions.extend(txns)

    # ── ESPP CSVs ────────────────────────────────────────────────────────
    for csv_path in sorted((DATA_RAW / "espp").glob("*.csv")):
        if rsu_sec:
            txns = parse_espp_csv(csv_path, "ESPP_BROKER_01", rsu_sec.id, fx)
            print(f"  ESPP {csv_path.name}: {len(txns)} transactions")
            all_transactions.extend(txns)

    # ── EPF CSVs ─────────────────────────────────────────────────────────
    for csv_path in sorted((DATA_RAW / "epf").glob("*.csv")):
        rows = parse_epf_csv(csv_path)
        print(f"  EPF  {csv_path.name}: {len(rows)} rows")
        all_retirement.extend(rows)

    # ── NPS CSVs ─────────────────────────────────────────────────────────
    for csv_path in sorted((DATA_RAW / "nps").glob("*.csv")):
        rows = parse_nps_csv(csv_path)
        print(f"  NPS  {csv_path.name}: {len(rows)} rows")
        all_retirement.extend(rows)

    # ── Kite Tradebook CSVs (Direct Equity) ──────────────────────────────
    stocks_dir = DATA_RAW / "stocks"
    seen_txn_ids = {t.txn_id for t in all_transactions}
    if stocks_dir.exists():
        for csv_path in sorted(stocks_dir.glob("*.csv")):
            if csv_path.name == "corporate_actions.csv":
                continue
            try:
                txns = parse_kite_csv(csv_path, "KITE_01")
                new_txns = [t for t in txns if t.txn_id not in seen_txn_ids]
                skipped = len(txns) - len(new_txns)
                seen_txn_ids.update(t.txn_id for t in new_txns)
                print(f"  Kite {csv_path.name}: {len(new_txns)} transactions"
                      + (f" ({skipped} duplicates skipped)" if skipped else ""))
                all_transactions.extend(new_txns)
            except Exception as e:
                print(f"  [WARN] Error parsing {csv_path.name}: {e}")

        # Discover stock securities and merge with config
        discovered = discover_securities(all_transactions)
        for sid, sec in discovered.items():
            if sid not in securities:
                securities[sid] = sec

    # ── PPF CSVs ────────────────────────────────────────────────────────
    ppf_dir = DATA_RAW / "ppf"
    if ppf_dir.exists():
        for csv_path in sorted(ppf_dir.glob("*.csv")):
            rows = parse_ppf_csv(csv_path)
            print(f"  PPF  {csv_path.name}: {len(rows)} rows")
            all_retirement.extend(rows)

    # ── FD CSVs ──────────────────────────────────────────────────────────
    all_fds = []
    fd_dir = DATA_RAW / "fd"
    if fd_dir.exists():
        for csv_path in sorted(fd_dir.glob("*.csv")):
            fds = parse_fd_csv(csv_path)
            print(f"  FD   {csv_path.name}: {len(fds)} entries")
            all_fds.extend(fds)

    # ── Bond CSVs ────────────────────────────────────────────────────────
    all_bonds = []
    bonds_dir = DATA_RAW / "bonds"
    if bonds_dir.exists():
        for csv_path in sorted(bonds_dir.glob("*.csv")):
            bonds = parse_bond_csv(csv_path)
            print(f"  Bond {csv_path.name}: {len(bonds)} entries")
            all_bonds.extend(bonds)

    # ── Engines ──────────────────────────────────────────────────────────
    print()
    lots   = build_lots(all_transactions)

    # Apply corporate actions if file exists
    corp_actions_path = DATA_RAW / "stocks" / "corporate_actions.csv"
    if corp_actions_path.exists():
        actions = parse_corporate_actions_csv(corp_actions_path)
        apply_corporate_actions(lots, actions)
        print(f"  Corporate actions: {len(actions)} applied")

    prices = []

    for sec in securities.values():
        if sec.type == "MutualFund":
            try:
                prices.append(fetch_nav(sec))
                print(f"  NAV  {sec.id}: fetched")
            except Exception as e:
                print(f"  [WARN] NAV failed for {sec.id}: {e}")
        elif sec.type == "EmployerStock":
            fetched = False
            if sec.ticker:
                try:
                    p = fetch_stock_price(sec.id, sec.ticker, today)
                    prices.append(p)
                    print(f"  Price {sec.id}: {sec.ticker} ${p.price:.2f} @ ₹{p.fx_rate_inr:.2f} → ₹{p.price_inr:.0f}")
                    fetched = True
                except Exception as e:
                    print(f"  [WARN] Auto-fetch failed for {sec.ticker}: {e}")
            if not fetched:
                mp = settings.get("manual_prices", {}).get(sec.id)
                if mp:
                    prices.append(manual_price(sec.id, mp["price_usd"], mp["fx_inr"], today))
                    print(f"  Price {sec.id}: manual (fallback) USD {mp['price_usd']} @ {mp['fx_inr']}")
        elif sec.type == "DirectEquity":
            try:
                p = fetch_nse_stock_price(sec.id, sec.id, today)
                prices.append(p)
                print(f"  Price {sec.id}: NSE ₹{p.price_inr:.2f}")
            except Exception as e:
                print(f"  [WARN] Yahoo Finance failed for {sec.id}: {e}")

    holdings   = compute_holdings(lots, prices, securities)

    # Add FD current values to holdings
    from src.models import Holding
    for fd in all_fds:
        val = compute_fd_current_value(fd, today)
        holdings.append(Holding(
            account_id="FD_MAIN", security_id=fd.fd_id,
            current_units=1, average_cost_inr=fd.principal,
            current_price_inr=val, current_value_inr=val,
            book_cost_inr=fd.principal,
            unrealized_gain_inr=val - fd.principal,
            asset_class="DebtFD", employer_stock=False,
            liquidity_bucket="Locked",
        ))

    # Add Bond current values to holdings
    for bond in all_bonds:
        holdings.append(Holding(
            account_id="BOND_MAIN", security_id=bond.bond_id,
            current_units=1, average_cost_inr=bond.purchase_price,
            current_price_inr=bond.purchase_price,
            current_value_inr=bond.purchase_price,
            book_cost_inr=bond.purchase_price,
            unrealized_gain_inr=0,
            asset_class="DebtBond", employer_stock=False,
            liquidity_bucket="Locked",
        ))

    allocation = compute_allocation(holdings, all_retirement, settings)
    total_investable = sum(h.current_value_inr for h in holdings if h.liquidity_bucket == "Liquid")
    rebalance = compute_rebalance(allocation, total_investable, settings)

    # XIRR split by geography
    _INDIA_CLASSES = {"IndiaEquity", "Debt"}
    _US_CLASSES    = {"USEquity", "EmployerStock"}

    def _segment_xirr(asset_classes):
        txns = [
            (t.txn_date, t.net_amount_inr)
            for t in all_transactions
            if securities.get(t.security_id)
            and securities[t.security_id].asset_class in asset_classes
            and securities[t.security_id].liquidity == "Liquid"
        ]
        value = sum(
            h.current_value_inr for h in holdings
            if h.asset_class in asset_classes and h.liquidity_bucket == "Liquid"
        )
        return compute_xirr(txns + [(today, value)]) if txns else float("nan")

    xirr_india = _segment_xirr(_INDIA_CLASSES)
    xirr_us    = _segment_xirr(_US_CLASSES)

    # Per-fund XIRR + benchmark comparison
    fund_xirrs = compute_fund_xirrs(all_transactions, holdings, securities, today)
    fund_benchmarks = compute_fund_benchmarks(all_transactions, holdings, securities, BENCHMARKS_DIR, today)
    weighted_bm = compute_weighted_benchmark(fund_benchmarks, holdings)
    weighted_alpha = xirr_india - weighted_bm if not (math.isnan(xirr_india) or math.isnan(weighted_bm)) else float("nan")

    if fund_benchmarks:
        print(f"\n  Benchmarks: {len(fund_benchmarks)} fund(s) compared")

    tax_lots = classify_lots(lots, securities, today, settings)

    # Income
    income_rows = compute_income(all_transactions, all_fds, all_bonds, today)

    # ITR capital gains
    capital_gains_report = compute_capital_gains(lots, all_transactions, securities, settings)

    # Tax harvesting
    harvest_plan = None
    if capital_gains_report and capital_gains_report.fy_reports:
        from src.engine.income import _fy_for_date
        current_fy = _fy_for_date(today)
        current_fy_report = next((r for r in capital_gains_report.fy_reports if r.fy == current_fy), None)
        if current_fy_report is None:
            from src.models import FYCapitalGains
            current_fy_report = FYCapitalGains(current_fy, [], [], [], [], [], 0, 0, 0, 0, 0)
        price_map = {p.security_id: p for p in prices}
        harvest_plan = compute_harvest_plan(lots, current_fy_report, price_map, securities, settings)

    warnings = validate(all_transactions, lots, holdings, prices, securities, accounts)

    if warnings:
        print(f"\n[WARN] {len(warnings)} integrity warning(s):")
        for w in warnings:
            print(f"       {w}")

    # ── History ─────────────────────────────────────────────────────────
    history_snapshots = read_history(HISTORY_PATH)

    # ── Build workbook ───────────────────────────────────────────────────
    print()
    data = PortfolioData(
        accounts=accounts,
        securities=securities,
        transactions=all_transactions,
        lots=lots,
        prices=prices,
        holdings=holdings,
        allocation=allocation,
        retirement_snapshots=all_retirement,
        tax_lots=tax_lots,
        warnings=warnings,
        xirr_india=xirr_india,
        xirr_us=xirr_us,
        as_of_date=today,
        settings=settings,
        history_snapshots=history_snapshots,
        rebalance=rebalance,
        fund_xirrs=fund_xirrs,
        fund_benchmarks=fund_benchmarks,
        weighted_benchmark_xirr=weighted_bm,
        weighted_alpha=weighted_alpha,
        income_rows=income_rows,
        fixed_deposits=all_fds,
        bonds=all_bonds,
        capital_gains_report=capital_gains_report,
        harvest_plan=harvest_plan,
    )
    build_workbook(data, OUTPUT_PATH)

    # Append current snapshot to history log
    liquid_value = sum(h.current_value_inr for h in holdings if h.liquidity_bucket == "Liquid")
    ret_holding = sum(h.current_value_inr for h in holdings if h.liquidity_bucket == "Retirement")
    latest_ret = {}
    for snap in sorted(all_retirement, key=lambda s: s.month):
        latest_ret[snap.account_id] = snap.closing_balance
    retirement_total = ret_holding + sum(latest_ret.values())
    employer_value = sum(h.current_value_inr for h in holdings if h.employer_stock)
    append_snapshot(HISTORY_PATH, today, liquid_value + retirement_total,
                    liquid_value, retirement_total, employer_value,
                    xirr_india, xirr_us)
    print(f"[OK] History snapshot appended: {HISTORY_PATH}")

    return data


def main():
    parser = argparse.ArgumentParser(description="Portfolio refresh")
    parser.add_argument("--refresh-nav", action="store_true",
                        help="Bust NAV cache and re-fetch all NAVs from mfapi.in")
    args = parser.parse_args()
    run_refresh(refresh_nav=args.refresh_nav)
    print(f"\n[DONE] Open: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
