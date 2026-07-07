"""
builder.py
----------
Orchestrates all 17 workbook sheets into a single portfolio.xlsx file.

PortfolioData is a flat dataclass carrying all computed data produced by
the engines. Pass it to build_workbook() to generate the workbook.
"""
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import xlsxwriter

from src.workbook.styles import register_formats
from src.workbook.sheets.dashboard_sheet    import write_dashboard_sheet
from src.workbook.sheets.readme_sheet       import write_readme_sheet
from src.workbook.sheets.accounts_sheet     import write_accounts_sheet
from src.workbook.sheets.securities_sheet   import write_securities_sheet
from src.workbook.sheets.transactions_sheet import write_transactions_sheet
from src.workbook.sheets.lots_sheet         import write_lots_sheet
from src.workbook.sheets.prices_sheet       import write_prices_sheet
from src.workbook.sheets.holdings_sheet     import write_holdings_sheet
from src.workbook.sheets.allocation_sheet   import write_allocation_sheet
from src.workbook.sheets.retirement_sheet   import write_retirement_sheet
from src.workbook.sheets.tax_sheet          import write_tax_sheet
from src.workbook.sheets.controls_sheet     import write_controls_sheet
from src.workbook.sheets.history_sheet      import write_history_sheet
from src.workbook.sheets.benchmark_sheet    import write_benchmark_sheet
from src.workbook.sheets.income_sheet       import write_income_sheet
from src.workbook.sheets.harvest_sheet      import write_harvest_sheet
from src.workbook.sheets.itr_sheet          import write_itr_sheet


@dataclass
class PortfolioData:
    accounts:             dict
    securities:           dict
    transactions:         list
    lots:                 list
    prices:               list
    holdings:             list
    allocation:           list
    retirement_snapshots: list
    tax_lots:             list
    warnings:             list
    xirr_india:           float   # XIRR for IndiaEquity + Debt holdings
    xirr_us:              float   # XIRR for USEquity + EmployerStock holdings
    as_of_date:           date
    settings:             dict
    history_snapshots:    list  = field(default_factory=list)
    rebalance:            dict  = field(default_factory=dict)
    fund_xirrs:           dict  = field(default_factory=dict)
    fund_benchmarks:      list  = field(default_factory=list)
    weighted_benchmark_xirr: float = field(default=float("nan"))
    weighted_alpha:       float = field(default=float("nan"))
    income_rows:          list  = field(default_factory=list)
    fixed_deposits:       list  = field(default_factory=list)
    bonds:                list  = field(default_factory=list)
    capital_gains_report: object = None
    harvest_plan:         object = None


def build_workbook(data: PortfolioData, output_path: Path):
    """
    Build the portfolio workbook and write it to output_path.

    Sheet order (grouped by purpose):
      ── Summary ──────────  Dashboard, README, Controls
      ── Portfolio State ──  Holdings, Allocation, Retirement
      ── Performance ──────  History, Benchmark
      ── Tax Intelligence ─  ITR Schedule CG, Tax (open lots), Harvest Optimiser, Income
      ── Raw Data ─────────  Transactions, Lots, Prices, Accounts, Securities
    """
    workbook = xlsxwriter.Workbook(str(output_path))
    fmt = register_formats(workbook)

    # ── Summary ──────────────────────────────────────────────────────────────
    write_dashboard_sheet(workbook,    fmt, data)
    write_readme_sheet(workbook,       fmt, data)
    write_controls_sheet(workbook,     fmt, data)

    # ── Portfolio State ───────────────────────────────────────────────────────
    write_holdings_sheet(workbook,     fmt, data)
    write_allocation_sheet(workbook,   fmt, data)
    write_retirement_sheet(workbook,   fmt, data)

    # ── Performance ───────────────────────────────────────────────────────────
    write_history_sheet(workbook,      fmt, data)
    write_benchmark_sheet(workbook,    fmt, data)

    # ── Tax Intelligence ──────────────────────────────────────────────────────
    write_itr_sheet(workbook,          fmt, data)
    write_tax_sheet(workbook,          fmt, data)
    write_harvest_sheet(workbook,      fmt, data)
    write_income_sheet(workbook,       fmt, data)

    # ── Raw Data ──────────────────────────────────────────────────────────────
    write_transactions_sheet(workbook, fmt, data)
    write_lots_sheet(workbook,         fmt, data)
    write_prices_sheet(workbook,       fmt, data)
    write_accounts_sheet(workbook,     fmt, data)
    write_securities_sheet(workbook,   fmt, data)

    workbook.close()
    print(f"[OK] Workbook saved: {output_path}")
