# Portfolio Manager

A Python-driven financial portfolio manager for Indian investors who hold mutual funds alongside RSU, ESPP, EPF, and NPS assets. Designed to run on a Raspberry Pi and produce a consolidated Excel workbook (`portfolio.xlsx`) for local review.

---

## Table of Contents

1. [Overview](#1-overview)
2. [Quick Start](#2-quick-start)
3. [Prerequisites](#3-prerequisites)
4. [Installation](#4-installation)
5. [Configuration](#5-configuration)
6. [Adding Your Data](#6-adding-your-data)
7. [Running the Tool](#7-running-the-tool)
8. [Understanding the Workbook](#8-understanding-the-workbook)
9. [Monthly Workflow](#9-monthly-workflow)
10. [Year-end Checklist](#10-year-end-checklist)
11. [Adding a New Fund or Security](#11-adding-a-new-fund-or-security)
12. [Troubleshooting](#12-troubleshooting)
13. [Architecture Overview](#13-architecture-overview)
14. [Running Tests](#14-running-tests)

---

## 1. Overview

This tool consolidates your complete financial picture into a single Excel workbook:

- **Mutual Funds (India):** Parsed from CAS PDFs downloaded from CAMS, KFintech, or MFCentral.
- **RSU and ESPP:** Maintained as manually updated CSVs. One row per vest/purchase event — you fill these in from your broker's PDFs.
- **EPF:** Maintained as a manually updated CSV.
- **NPS Tier 1:** Maintained as a manually updated CSV.

Every refresh produces `portfolio.xlsx` with 17 sheets covering transactions, lot-level positions, NAV-based valuations, XIRR, asset allocation, tax harvesting, capital gains, and a top-level dashboard. Open the file locally with LibreOffice Calc or copy it to your Mac via `scp`.

Key design decisions:

- **FIFO lot matching** throughout — no average cost.
- **All values in INR.** USD amounts from RSU/ESPP are converted at the transaction-date FX rate you supply.
- **RSU unvested shares are excluded** from investable totals.
- **EPF and NPS are excluded from investable assets** and shown separately as retirement corpus.
- **`data/raw/` is read-only.** Parsers never write into it.

---

## 2. Quick Start

If you have Python 3.11 and all config files ready:

```bash
cd /path/to/portfolio
pip install -r requirements.txt
# Drop your data files into data/raw/ (see Section 6)
# Fill in config/accounts.yaml, config/securities.yaml, config/settings.yaml
python3 scripts/refresh.py
```

The workbook lands at `portfolio.xlsx`. Open it with LibreOffice Calc on the Pi, or copy to your Mac:

```bash
scp user@yourhost:/path/to/portfolio/portfolio.xlsx ~/Desktop/
```

---

## 3. Prerequisites

- Python 3.11 (check with `python3 --version`)
- pip
- CAS statement from MFCentral as **XLSX** (preferred) or PDF from CAMS/KFintech (fallback)
- `pdftotext` system tool — only needed if using PDF fallback (`sudo apt install poppler-utils`)
- RSU/ESPP data entered manually into `data/raw/rsu/rsu_manual.csv` and `data/raw/espp/espp_manual.csv`
- EPF passbook data and NPS statement data (entered manually as CSV)

---

## 4. Installation

Uses system Python 3.11 — no virtual environment required.

```bash
cd /path/to/portfolio
pip install -r requirements.txt
```

The `requirements.txt` covers:

```
xlsxwriter>=3.1.0
scipy>=1.13.0
pyyaml>=6.0
python-dateutil>=2.9.0
requests>=2.31.0
pytest>=8.0.0
openpyxl>=3.1.0
```

`openpyxl` handles MFCentral XLSX parsing. `pdftotext` (from the `poppler-utils` system package) is the fallback for CAS PDFs — it is not a Python package and only needed if you use PDF instead of XLSX.

The directory structure is already in place. If starting fresh:

```bash
mkdir -p data/raw/cas data/raw/capital_gains data/raw/rsu data/raw/espp data/raw/epf data/raw/nps
mkdir -p data/processed
```

Never add `data/raw/` to a public repository — it contains your personal financial data.

---

## 5. Configuration

All user-editable configuration lives in `config/`. There are three files.

### config/accounts.yaml

One entry per account. The `id` is the key used throughout the system.

```yaml
accounts:
  - id: MF_CAMS_01
    name: "Mutual Funds - CAMS"
    type: MutualFund
    institution: CAMS
    owner: self
    country: IN
    currency: INR
    liquidity: Liquid

  - id: RSU_BROKER_01
    name: "RSU - Your Broker"
    type: RSU
    institution: YourBroker
    owner: self
    country: US
    currency: USD
    liquidity: Liquid

  - id: ESPP_BROKER_01
    name: "ESPP - Your Broker"
    type: ESPP
    institution: YourBroker
    owner: self
    country: US
    currency: USD
    liquidity: Liquid

  - id: EPF_MAIN
    name: "EPF - EPFO"
    type: EPF
    institution: EPFO
    owner: self
    country: IN
    currency: INR
    liquidity: Retirement

  - id: NPS_TIER1
    name: "NPS - Tier 1"
    type: NPS
    institution: NPS
    owner: self
    country: IN
    currency: INR
    liquidity: Retirement
```

### config/securities.yaml

One entry per instrument. Mutual fund schemes use their CAS PDF name for NAV lookup. The employer stock uses a `ticker` for display. EPF and NPS are `SyntheticRetirement` entries.

```yaml
securities:
  - id: TATA_SMALL_CAP_G
    name: "Tata Small Cap Fund - Direct Plan - Growth"
    isin: INF277K011O1
    type: MutualFund
    asset_class: IndiaEquity
    sub_asset_class: SmallCap
    geography: IN
    employer_stock: false
    liquidity: Liquid

  - id: EMPLOYER_STOCK
    name: "Your Company - TICKER"
    ticker: TICKER
    type: EmployerStock
    asset_class: EmployerStock
    sub_asset_class: EmployerStock
    geography: US
    employer_stock: true
    liquidity: Liquid
    espp_discount: 0.15

  - id: EPF_CORPUS
    name: "EPF Corpus"
    type: SyntheticRetirement
    asset_class: RetirementDebt
    sub_asset_class: ProvidentFund
    geography: IN
    employer_stock: false
    liquidity: Retirement
```

### config/settings.yaml

Global settings, tax rules, allocation targets, and optional Telegram credentials.

```yaml
settings:
  base_currency: INR
  workbook_output: portfolio.xlsx
  default_fx_source: manual

target_allocation:
  IndiaEquity:      0.40
  EmployerStock:    0.20    # RSU + ESPP; split with USEquity when you hold non-employer US stocks
  Debt:             0.10
  RetirementEquity: 0.15
  RetirementDebt:   0.15
  Cash:             0.00

concentration_alerts:
  employer_stock_max: 0.10    # Warn if employer stock > 10% of total
  single_fund_max:    0.20    # Warn if any one fund > 20% of investable

tax_rules:
  equity_stcg_months:    12      # India equity LTCG threshold
  us_equity_stcg_months: 24      # Foreign equity LTCG threshold (US stocks, RSU, ESPP)
  # Debt MFs: always STCG at slab rate (Finance Act 2023, Sec 50AA) — no config needed
  ltcg_exemption_inr:    125000  # India equity LTCG exemption (Sec 112A)
  india_equity_ltcg_rate: 0.125  # 12.5% flat (Sec 112A)
  india_equity_stcg_rate: 0.20   # 20% flat (Sec 111A)
  us_equity_ltcg_rate:    0.125  # 12.5% flat, no indexation (Sec 112, Budget 2024)
  us_equity_stcg_rate:    0.30   # Slab rate; assume 30%

# Telegram delivery — optional. Leave as-is to skip.
telegram:
  bot_token: "REPLACE_WITH_YOUR_BOT_TOKEN"
  chat_id:   "REPLACE_WITH_YOUR_CHAT_ID"

fx_rates:
  # Add one entry per RSU vest date and ESPP purchase date.
  # Use RBI reference rate: https://www.rbi.org.in/Scripts/ReferenceRateArchive.aspx
  "2026-02-27": 87.10   # ESPP purchase
  "2026-03-18": 87.30   # RSU vest
  "2026-06-17": 84.50   # RSU vest

manual_prices:
  EMPLOYER_STOCK:
    price_usd: 212      # fallback only — auto-fetched from Yahoo Finance on each refresh
    fx_inr:    83.00    # fallback only — USD/INR also auto-fetched from Yahoo Finance
```

---

## 6. Adding Your Data

### Mutual Fund CAS (MFCentral — preferred)

1. Log in to [mfcentral.com](https://www.mfcentral.com).
2. Go to **Reports → Consolidated Account Statement → Detailed → All periods**.
3. Download as **XLSX** (Excel format). No password needed.
4. Drop the XLSX into `data/raw/cas/`. Example filename: `CAS_MFCentral_2026-06.xlsx`.

If any `.xlsx` file is present in `data/raw/cas/`, the tool uses it and ignores all PDFs. Old XLSX files can stay — but since MFCentral XLSX covers all history from a single download, you typically only need the latest one.

**PDF fallback (CAMS / KFintech):** If no XLSX is present, the tool falls back to PDF files in `data/raw/cas/`. Download from [cams.com](https://www.cams.com) or [kfintech.com](https://mfs.kfintech.com) as a password-protected PDF; use your PAN+DOB as the password. Requires `pdftotext` (`sudo apt install poppler-utils`).

For capital gains statements, download separately and drop into `data/raw/capital_gains/`.

### RSU / ESPP

Most brokers do not provide a simple CSV export. Instead, maintain two manually-edited files — one row per vest or purchase event.

**`data/raw/rsu/rsu_manual.csv`** — one row per RSU vest:

```
VestDate,AwardID,AwardDate,GrossShares,WithheldShares,NetShares,FMV_USD,Notes
2025-09-15,A001,,,,25,150.00,From Q3 account statement
2026-03-15,A002,2025-04-01,40,15,25,200.00,
```

- Source: your broker's "Restricted Stock Activity" lapse PDF (for gross/withheld/net shares and FMV) or the quarterly account statement (for net shares only).
- `NetShares` and `FMV_USD` are required; the rest are optional.
- Leave `AwardDate`, `GrossShares`, `WithheldShares` blank with commas if not on the lapse PDF.

**`data/raw/espp/espp_manual.csv`** — one row per ESPP purchase:

```
PurchaseDate,Shares,PurchasePrice_USD,PurchaseFMV_USD,OfferingFMV_USD,Notes
2026-02-01,30,85.00,100.00,160.00,
```

- Source: your broker's account statement — look for the ESPP purchase entry showing discounted purchase price and acquisition FMV.
- `Shares` and `PurchasePrice_USD` (the discounted price you paid) are required.

After adding rows, add the corresponding USD→INR FX rates to `config/settings.yaml` under `fx_rates`.

### EPF

Maintain `data/raw/epf/epf.csv` (one combined file — the parser reads all CSVs in the folder). Columns:

```
Month,EmployeeContribution,EmployerContribution,Interest,ClosingBalance,Notes
2025-04-01,5000,5000,0,200000,
2026-03-01,5000,5000,2400,350000,Annual interest credited
```

- `Month` format is `YYYY-MM-DD` — use the 1st of the month
- `Interest` is credited **once a year** as a lump sum — it appears in your EPFO passbook usually in April or May for the previous financial year. Put it in the March row (or whichever month it appears). Leave it `0` for all other months.
- Only the latest row's `ClosingBalance` is used for the dashboard — you can add one row now and back-fill history later

**EPF interest rate:** Fixed annually by EPFO's Central Board of Trustees. Current rate is **8.25% for FY 2025-26** (same as 2024-25). Historically ranges 8.1%–8.65%. Check [epfindia.gov.in](https://www.epfindia.gov.in) for updates each April.

Source: EPFO passbook at [passbook.epfindia.gov.in](https://passbook.epfindia.gov.in).

### NPS Tier 1

Maintain `data/raw/nps/nps.csv`. Columns:

```
Month,EmployeeContribution,EmployerContribution,VoluntaryContribution,ClosingBalance,Scheme,Notes
2025-04-01,2000,2000,0,150000,NPS Tier 1,
2026-03-01,2000,2000,0,175000,NPS Tier 1,
```

- Same `YYYY-MM-DD` date format as EPF
- `VoluntaryContribution` covers any 80CCD(1B) top-ups
- Only the latest `ClosingBalance` is used by the dashboard
- You do **not** need to track returns separately — just update `ClosingBalance` each month from the NPS portal. The balance already reflects NAV appreciation.

**NPS returns:** Market-linked, not a fixed rate. Returns depend on your fund manager and asset allocation:

| Scheme | Invests in | Typical long-term return |
|--------|------------|--------------------------|
| E (Equity) | Stocks | 10–14% p.a. |
| C (Corporate Debt) | Bonds | 7–9% p.a. |
| G (Govt Securities) | G-Secs | 6–8% p.a. |

Check your fund's actual returns at [npstrust.org.in](https://npstrust.org.in/weekly-snapshot-nps-schemes).

Source: NPS portal at [npscra.nsdl.co.in](https://npscra.nsdl.co.in) or your employer's NPS nodal office.

---

## 7. Running the Tool

Always run from the portfolio root directory:

```bash
cd /path/to/portfolio
```

**Full refresh — rebuild workbook:**

```bash
python3 scripts/refresh.py
```

Telegram delivery is skipped automatically if `bot_token` is still set to `REPLACE_WITH_YOUR_BOT_TOKEN`.

**Force fresh NAV fetch (bypass cache):**

```bash
python3 scripts/refresh.py --refresh-nav
```

**Integrity check only — no workbook rebuild:**

```bash
python3 scripts/validate.py
```

The validate script checks that all security IDs referenced in transactions exist in `securities.yaml` and that lot quantities are non-negative.

---

## 8. Understanding the Workbook

`portfolio.xlsx` contains 17 sheets, grouped by purpose: Summary → Portfolio State → Performance → Tax Intelligence → Raw Data.

### README

A brief legend embedded in the workbook itself — sheet names, column definitions, color coding, and the date/time the file was generated.

### Accounts

Lists all accounts from `accounts.yaml` with their type, custodian, currency, and the count of transactions loaded for each.

### Securities

Lists all securities from `securities.yaml` with current NAV or price, the source of that price, and the timestamp of the last fetch.

### Transactions

Every transaction across all accounts and asset classes in chronological order. Columns: Date, Account, Security, Type (Buy/Vest/Purchase/Contribution), Units, Price (INR), Amount (INR), FX Rate (if applicable), Lot ID.

### Lots

One row per open lot (FIFO). Shows the acquisition date, units remaining, cost basis per unit, total cost basis, current value, unrealised gain/loss, and holding period in days. Closed lots are not shown here — they appear in the Tax sheet.

### Prices

Current prices and NAVs for all securities. Mutual fund NAVs are fetched from `api.mfapi.in`. Employer stock price and USD/INR FX rate are auto-fetched from Yahoo Finance (ticker configured in `securities.yaml`); the values in `manual_prices` in `settings.yaml` serve as a fallback if the Yahoo Finance fetch fails. The cache timestamp is shown so you know how stale the data is.

### Holdings

Aggregated view by security. For each security: total units held, average cost basis (for reference only — FIFO is used for tax), current price, current value (INR), weight in investable portfolio, and weight in total net worth.

### Allocation

Compares your actual allocation across asset classes against your targets from `settings.yaml`. Shows drift in percentage points. Cells outside tolerance are highlighted.

### Retirement

EPF and NPS shown separately. Total retirement corpus, projected corpus at age 60 (simple projection at EPF interest rate), and the breakdown between employee, employer, and voluntary contributions.

### Tax

Closed lots with realised gains and losses. Columns: Security, Buy Date, Sell Date, Holding Days, Type (STCG/LTCG), Proceeds, Cost Basis, Gain/Loss (INR), Estimated Tax. Also shows open lots that are candidates for tax-loss harvesting — those with unrealised losses where selling would reduce your tax liability.

Tax classification rules applied:
- **India Equity (MF):** LTCG if held > 12 months (12.5%), else STCG (20%)
- **US Equity / RSU / ESPP:** LTCG if held > 24 months (12.5%), else STCG (30% slab) — Budget 2024
- **Debt MF:** Always STCG at slab rate (30%) regardless of holding period — Finance Act 2023, Sec 50AA

### Controls

Validation warnings and data quality flags. Examples: missing FX rate for a transaction date, a security in transactions that is not in `securities.yaml`, a NAV that is more than 5 days stale, employer stock concentration above the threshold.

### Dashboard

The top-level summary intended for a quick monthly review:

- **Total Net Worth (INR):** Investable assets plus retirement corpus.
- **Investable Assets (INR):** Everything except EPF and NPS.
- **Retirement Corpus (INR):** EPF + NPS closing balance.
- **Employer Stock Concentration %:** Employer RSU/ESPP as a percentage of investable assets. Highlighted in red if above the threshold in `settings.yaml`.
- **XIRR — India (MF + Debt):** Internal rate of return on India mutual fund and debt positions using `scipy.optimize.brentq`.
- **XIRR — US (RSU + ESPP):** Internal rate of return on US employer stock positions.
- **Asset Allocation Breakdown:** Bar chart and table.
- **Top 5 Holdings by Value.**
- **Controls Summary:** Count of warnings, with a prompt to check the Controls sheet if non-zero.

### History

Month-over-month net worth snapshots. Each row records the total net worth, investable assets, retirement corpus, and employer stock value on that date. Used for trend tracking and the monthly digest bot message.

### Benchmark

Per-fund XIRR compared against assigned benchmark XIRR. Shows alpha (fund XIRR − benchmark XIRR) and a weighted portfolio-level alpha.

### ITR Schedule CG

Per-FY realised capital gains grouped by ITR schedule: 111A (India equity STCG), 112A (India equity LTCG), Foreign STCG, Foreign LTCG, and Debt. Includes a year-over-year summary table and detailed lot-level gain/loss per schedule.

### Harvest Optimiser

FIFO-aware tax harvest recommendations at the security level (India mandates FIFO). Two sections: (1) **Loss Harvesting** — securities with net FIFO losses to offset realised LTCG, and (2) **LTCG Exemption Utilisation** — profitable LTCG holdings to sell and rebuy tax-free within the ₹1.25L exemption (no wash sale rule in India). Shows summary metrics, FIFO lot counts, date ranges, book cost, market value, and net P&L. Flags "ACTION REQUIRED" when taxable LTCG exceeds the exemption.

### Income

Combined income sheet covering all non-capital-gains income: MF dividends, FD interest, and bond coupons, aggregated by financial year.

---

## 9. Monthly Workflow

Do this at the start of each month (or whenever you want a fresh view).

**Step 1 — Download fresh CAS XLSX**

Log in to [mfcentral.com](https://www.mfcentral.com) → Reports → CAS → Detailed → All periods → download as XLSX. Drop it into `data/raw/cas/`. Old files can stay — if any XLSX is present, PDFs are ignored automatically.

**Step 2 — Update RSU/ESPP CSVs if there were new events**

If any RSU vested or an ESPP purchase occurred since your last refresh, add a row to the relevant manual CSV:
- RSU vest → `data/raw/rsu/rsu_manual.csv`
- ESPP purchase → `data/raw/espp/espp_manual.csv`

Source the data from your broker's lapse PDF or quarterly account statement.

Add the new transaction dates and their USD→INR FX rates to `config/settings.yaml` under `fx_rates`.

**Step 3 — Update EPF CSV**

Open your EPF passbook and add the latest month's row to your EPF CSV in `data/raw/epf/`.

**Step 4 — Update NPS CSV**

Log in to the NPS portal and add the latest month's row to your NPS CSV in `data/raw/nps/`.

**Step 5 — Run the refresh**

```bash
cd /path/to/portfolio
python3 scripts/refresh.py
```

**Step 6 — Open the workbook**

Option A — Open directly on the Pi:
```bash
libreoffice --calc portfolio.xlsx
```

Option B — Copy to your Mac and open there:
```bash
scp user@yourhost:/path/to/portfolio/portfolio.xlsx ~/Desktop/
```

**Step 7 — Review key metrics**

- Dashboard: net worth trend, investable asset XIRR.
- Allocation sheet: check drift from targets.
- Controls sheet: resolve any warnings before next month.
- Employer stock concentration: act if above 10%.

---

## 10. Year-end Checklist

Run this process in March before the Indian financial year closes, and again in April for the new year.

1. **Cross-check Tax sheet against official capital gains statement.** Download the capital gains statement from CAMS/KFintech/MFCentral and compare totals for STCG and LTCG to the Tax sheet in the workbook. Investigate any discrepancy before filing.

2. **Review harvest candidates.** The Tax sheet flags open lots with unrealised losses. Consider whether realising those losses before year-end reduces your net tax liability.

3. **Check LTCG exemption utilisation.** If your total LTCG is below the Rs 1.25 lakh exemption, there may be room to book additional gains tax-free.

4. **Archive the year-end workbook:**

    ```bash
    cp portfolio.xlsx portfolio_$(date +%Y)_yearend.xlsx
    ```

5. **Reconcile EPF and NPS contributions** against Form 16 (Section 80C / 80CCD entries).

6. **Update FX rates in settings.yaml** for any RSU/ESPP transactions in the new financial year.

---

## 11. Adding a New Fund or Security

**To add a new mutual fund scheme:**

1. Get the fund's ISIN from your CAS PDF (shown in the scheme header line).
2. Add an entry to `config/securities.yaml` — set `name` to exactly match the scheme name in the CAS PDF, and `isin` to the ISIN code. The NAV fetcher searches mfapi.in by name.
3. Drop a fresh CAS PDF covering this folio into `data/raw/cas/`.
4. Run `python3 scripts/validate.py` to confirm the security is recognised.

**To add a new RSU vest or ESPP purchase:**

1. Ensure `EMPLOYER_STOCK` (or your employer stock ID) is in `config/securities.yaml`.
2. Add a new row to `data/raw/rsu/rsu_manual.csv` or `data/raw/espp/espp_manual.csv`.
3. Add the transaction-date FX rate to `config/settings.yaml` under `fx_rates`.
   The stock's current price and USD/INR rate are fetched automatically from Yahoo Finance on each refresh; `manual_prices.EMPLOYER_STOCK` in `settings.yaml` is only used as a fallback if Yahoo Finance is unreachable.

**To add a new EPF or NPS account** (e.g., after changing jobs):

1. Add a new account entry to `config/accounts.yaml` with a distinct `id`.
2. Create a new CSV file in `data/raw/epf/` or `data/raw/nps/` for that account.
3. Add a new synthetic security to `config/securities.yaml` if you want to track it separately.

---

## 12. Troubleshooting

### NAV not found for a mutual fund

**Symptom:** The Prices sheet shows `NAV_MISSING` for a scheme, or the refresh script logs a warning like `Could not fetch NAV for AXIS_BLUECHIP_DIRECT_G`.

**Fix:**

1. Check that the `name` field in `config/securities.yaml` matches the scheme name as it appears on `api.mfapi.in`. The NAV fetcher searches by name — even a small spelling difference will cause a miss.
2. Try fetching manually:
    ```bash
    curl "https://api.mfapi.in/mf/search?q=Axis+Bluechip+Direct+Growth"
    ```
3. If the API is unreachable (network issue), the cached NAV from `.nav_cache.json` is used. Delete the cache and retry once connectivity is restored:
    ```bash
    rm .nav_cache.json && python3 scripts/refresh.py --refresh-nav
    ```

### CAS parser error

**Symptom:** The refresh script exits with a traceback in `src/parsers/cas_parser.py`, often mentioning a page number or a regex failure.

**Fix:**

1. Open the CAS PDF manually and check if the format looks different from previous months. CAMS and KFintech occasionally change their PDF layout.
2. Check that the PDF is not password-protected. If it is, unlock it first:
    ```bash
    qpdf --password=YOURPANDDMMYYYY --decrypt input.pdf output_unlocked.pdf
    ```
    Then move the unlocked version into `data/raw/cas/`.
3. Run validate to isolate the specific file:
    ```bash
    python3 scripts/validate.py
    ```

### Telegram delivery (deferred)

Telegram delivery is implemented but currently disabled — Telegram is temporarily blocked in India. The workbook is available locally at `portfolio.xlsx`. When Telegram becomes available again, set `bot_token` and `chat_id` in `config/settings.yaml` with real values to enable delivery.

### RSU/ESPP USD amounts look wrong in INR

**Symptom:** Holdings or Lots sheet shows USD amounts that appear unconverted, or INR values that are far off.

**Fix:**

1. Check `config/settings.yaml` under `fx_rates`. Every transaction date in your RSU/ESPP CSV must have a corresponding entry.
2. The Controls sheet will flag any transaction with a missing FX rate.
3. Add the missing dates with the correct exchange rate (use RBI reference rate for the date) and re-run.

### Validate reports negative lot quantities

**Symptom:** `python scripts/validate.py` reports a lot with negative units remaining.

**Cause:** Typically a duplicate transaction — the same file was imported twice, or two files cover overlapping periods.

**Fix:**

1. Check `data/raw/cas/` for overlapping files. If using XLSX, keep only the latest full-history XLSX. If using PDF, remove older PDFs that overlap with newer ones.
2. Check `data/raw/rsu/` or `data/raw/espp/` for duplicate CSVs.
3. Re-run validate after removing duplicates.

---

## 13. Architecture Overview

The codebase is split into three layers.

**Layer 1 — Raw inputs (`data/raw/`)**

Immutable source files. Parsers read from here and never write to it. The folder is structured by asset class: `cas/`, `capital_gains/`, `rsu/`, `espp/`, `epf/`, `nps/`.

**Layer 2 — Python engine (`src/`)**

- `models.py` — dataclasses for Transaction, Lot, Holding, Security, Account.
- `config_loader.py` — reads and validates all three YAML config files.
- `parsers/` — one parser per source format. Each parser returns a list of `Transaction` objects.
  - `cas_xlsx_parser.py` — parses MFCentral CAS XLSX files using `openpyxl`. Primary format. Reads the "Transaction Details" sheet; zero-amount rows (address updates, cancellations) are auto-skipped.
  - `cas_parser.py` — PDF fallback. Uses the system `pdftotext` binary (`poppler-utils`) to extract text, then parses with regex. Used only when no XLSX is present in `data/raw/cas/`.
  - `rsu_parser.py` and `espp_parser.py` — CSV parsers for the manually-maintained broker-format CSVs.
  - `retirement_parser.py` — CSV parsers for EPF and NPS balance snapshots.
- `engine/` — stateless computation modules.
  - `lot_engine.py` — FIFO lot matching. Accepts sorted transactions, returns open and closed lots.
  - `holdings.py` — aggregates lots into per-security holdings.
  - `prices.py` — fetches NAVs from api.mfapi.in, reads FX rates from config, manages cache.
  - `allocation.py` — computes asset class weights and drift from targets.
  - `xirr.py` — XIRR calculation using `scipy.optimize.brentq`.
  - `tax.py` — classifies closed lots as STCG/LTCG, applies rates, identifies harvest candidates.
- `validator.py` — cross-checks data integrity. Called by `scripts/validate.py` and at the start of each refresh.
- `workbook/` — Excel generation.
  - `builder.py` — orchestrates sheet creation using xlsxwriter.
  - `styles.py` — shared cell formats and colour palette.
  - `sheets/` — one module per sheet (dashboard.py, holdings.py, tax.py, etc.).

**Layer 3 — Output**

`portfolio.xlsx` generated by xlsxwriter. Open with LibreOffice Calc on the Pi or copy to your Mac via `scp`. Telegram delivery is implemented but skipped if `bot_token` is the placeholder value.

**Entry point**

`scripts/refresh.py` wires all layers together: load config, parse all sources, run lot engine, fetch prices, compute derived data, build workbook, and optionally deliver via Telegram.

---

## 14. Running Tests

Tests use synthetic fixture data only — no real financial data is used or required.

```bash
cd /path/to/portfolio
python3 -m pytest tests/ -v
```

Test data is embedded directly in test files as inline strings — no external fixture files are needed.

The lot engine tests cover FIFO matching edge cases: partial sells, same-day transactions, lots spanning multiple buy dates.

The XIRR tests use a known cash flow series with a verified result.

To run a specific test file:

```bash
python3 -m pytest tests/test_lot_engine.py -v
```

To run with coverage:

```bash
python3 -m pytest tests/ --cov=src --cov-report=term-missing
```
