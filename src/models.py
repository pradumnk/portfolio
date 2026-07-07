"""
models.py
---------
All portfolio dataclasses. Used by every parser and engine.

Sign convention:
  - Investment outflow = negative float
  - Proceeds inflow   = positive float
"""
from dataclasses import dataclass, field
from datetime import date
from typing import Optional


@dataclass
class Account:
    id: str
    name: str
    type: str           # MutualFund | RSU | ESPP | EPF | NPS
    institution: str
    owner: str
    country: str        # IN | US
    currency: str       # INR | USD
    liquidity: str      # Liquid | Retirement


@dataclass
class Security:
    id: str
    name: str
    type: str           # MutualFund | EmployerStock | SyntheticRetirement | DirectEquity
    asset_class: str    # IndiaEquity | USEquity | Debt | Gold | DirectEquity | RetirementEquity | RetirementDebt | EmployerStock | Cash
    sub_asset_class: str
    geography: str      # IN | US
    employer_stock: bool
    liquidity: str      # Liquid | Retirement
    isin: Optional[str] = None
    ticker: Optional[str] = None
    benchmark: Optional[str] = None
    exit_load_days: Optional[int] = None


@dataclass
class Transaction:
    txn_id: str
    txn_date: date
    account_id: str
    security_id: str
    txn_type: str       # Buy|Sell|SIP|SwitchIn|SwitchOut|Dividend|RSUVest|RSUSell|
                        # ESPPPurchase|ESPPSell|EmployeeContribution|EmployerContribution|
                        # InterestCredit|Fee|TaxWithheld
    units: float
    price_per_unit: float
    gross_amount: float     # negative = outflow, positive = inflow
    fees: float
    taxes: float
    net_amount: float
    currency: str           # INR | USD
    fx_rate_inr: float      # 1.0 for INR transactions
    net_amount_inr: float
    source_file: str
    settle_date: Optional[date] = None
    lot_reference: Optional[str] = None
    comments: Optional[str] = None


@dataclass
class Lot:
    lot_id: str
    account_id: str
    security_id: str
    open_txn_id: str
    open_date: date
    open_units: float
    remaining_units: float
    open_cost_inr: float
    cost_per_unit_inr: float
    lot_type: str               # SIP | Buy | RSUVest | ESPPPurchase
    asset_class: str
    holding_period_start: Optional[date] = None
    vested_flag: Optional[bool] = None
    grant_date: Optional[date] = None
    vest_date: Optional[date] = None
    notes: Optional[str] = None


@dataclass
class Price:
    price_date: date
    security_id: str
    price: float
    currency: str           # INR | USD
    fx_rate_inr: float      # 1.0 for INR prices
    price_inr: float
    source: str             # api | cache | manual


@dataclass
class Holding:
    account_id: str
    security_id: str
    current_units: float
    average_cost_inr: float
    current_price_inr: float
    current_value_inr: float
    book_cost_inr: float
    unrealized_gain_inr: float
    asset_class: str
    employer_stock: bool
    liquidity_bucket: str       # Liquid | Retirement


@dataclass
class AllocationRow:
    asset_class: str
    current_value_inr: float
    current_weight: float
    target_weight: float
    drift: float
    rebalance_flag: bool


@dataclass
class RetirementSnapshot:
    month: date             # First day of the month
    account_id: str         # EPF_MAIN | NPS_TIER1
    employee_contribution: float
    employer_contribution: float
    interest_or_returns: float
    closing_balance: float
    notes: Optional[str] = None


@dataclass
class BenchmarkPrice:
    date: date
    close_value: float
    benchmark_name: str


@dataclass
class FixedDeposit:
    fd_id: str
    bank: str
    open_date: date
    maturity_date: date
    principal: float
    rate: float                 # Annual rate as percentage (7.10 = 7.10%)
    compounding: str            # Quarterly | Monthly | Annual


@dataclass
class Bond:
    bond_id: str
    name: str
    face_value: float
    coupon_rate: float          # Annual coupon as percentage
    coupon_frequency: str       # Annual | SemiAnnual
    purchase_date: date
    maturity_date: date
    purchase_price: float


@dataclass
class IncomeRow:
    fy: str                     # "2026-27"
    source_type: str            # "MF Dividend" | "FD Interest" | "Bond Coupon"
    security_id: str
    amount: float


@dataclass
class GainRow:
    security_id: str
    buy_date: date
    sell_date: date
    quantity: float
    cost_basis: float
    sale_proceeds: float
    gain_loss: float
    holding_months: int


@dataclass
class FYCapitalGains:
    fy: str
    schedule_111a: list         # India equity STCG
    schedule_112a: list         # India equity LTCG
    schedule_foreign_stcg: list
    schedule_foreign_ltcg: list
    schedule_debt: list
    total_realised_gain: float
    total_realised_loss: float
    net_realised: float
    ltcg_exemption_used: float
    net_taxable_ltcg: float


@dataclass
class CapitalGainsReport:
    fy_reports: list            # list[FYCapitalGains]


@dataclass
class HarvestCandidate:
    security_id: str
    account_id: str
    units_to_sell: float        # total FIFO units from oldest
    num_lots: int               # how many FIFO lots consumed
    buy_date_oldest: date       # first lot date
    buy_date_newest: date       # last consumed lot date
    holding_months: int         # of oldest lot
    tax_category: str           # STCG if any consumed lot is STCG, else LTCG
    book_cost: float            # total across consumed lots
    current_value: float        # total at current price
    net_pnl: float              # negative = harvested loss
    exit_load_free: bool        # all consumed lots past exit load


@dataclass
class HarvestPlan:
    fy: str
    realised_ltcg_so_far: float
    ltcg_exemption_limit: float
    exemption_remaining: float
    recommended_sells: list     # list[HarvestCandidate] — loss harvesting
    total_harvestable_loss: float
    net_taxable_after_harvest: float
    warnings: list              # list[str]
    gain_harvests: list = field(default_factory=list)    # list[HarvestCandidate] — LTCG exemption utilisation
    gain_harvest_total: float = 0.0                      # total bookable LTCG
