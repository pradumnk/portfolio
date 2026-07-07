"""README sheet — full usage guide, data formats, and annual refresh workflow."""


def write_readme_sheet(workbook, fmt, data):
    ws = workbook.add_worksheet("README")
    ws.set_column(0, 0, 36)
    ws.set_column(1, 1, 82)

    row = [0]

    def hdr(title):
        ws.write(row[0], 0, title, fmt["header"])
        ws.write(row[0], 1, "",    fmt["header"])
        row[0] += 1

    def sec(title):
        ws.write(row[0], 0, "", fmt["text"])
        ws.write(row[0], 1, "", fmt["text"])
        row[0] += 1
        ws.write(row[0], 0, title, fmt["subheader"])
        ws.write(row[0], 1, "",    fmt["subheader"])
        row[0] += 1

    def ln(key, value):
        ws.write(row[0], 0, key,   fmt["text"])
        ws.write(row[0], 1, value, fmt["text"])
        row[0] += 1

    # ── Title ──────────────────────────────────────────────────────────────
    hdr("Portfolio Manager")
    ln("Last Refreshed",  str(data.as_of_date))
    ln("Base Currency",   "INR — USD amounts converted at transaction-date FX rate")
    ln("Lot Matching",    "FIFO (first-in first-out) throughout — not average cost")
    ln("XIRR",            "Split: India (MF + Debt) and US (RSU + ESPP) shown separately on Dashboard")
    ln("Retirement",      "EPF and NPS excluded from investable total — see Retirement sheet")
    ln("Employer Stock",  "RSU + ESPP positions combined under a single EMPLOYER_STOCK security")

    # ── Annual Refresh Checklist ───────────────────────────────────────────
    sec("Annual Refresh Checklist  (repeat for each year or after any new event)")
    ln("Step 1 — CAS XLSX",
       "Log in to mfcentral.com → Reports → CAS → Detailed → All periods → download as XLSX. "
       "Drop XLSX into  data/raw/cas/  (any filename). If any .xlsx is present, PDFs are ignored automatically. "
       "PDF fallback (CAMS/KFintech): place .pdf files in data/raw/cas/ — used only when no .xlsx exists.")
    ln("Step 2 — RSU vests",
       "For each new RSU vest: add one row to  data/raw/rsu/rsu_manual.csv  (see RSU Format section). "
       "Source: your broker Restricted Stock Activity lapse PDF or quarterly account statement.")
    ln("Step 3 — ESPP purchases",
       "For each new ESPP purchase: add one row to  data/raw/espp/espp_manual.csv  (see ESPP Format section). "
       "Source: your broker ESPP purchase confirmation statement.")
    ln("Step 4 — FX rates",
       "For each new RSU vest date and ESPP purchase date, add one entry under fx_rates in "
       "config/settings.yaml:      \"YYYY-MM-DD\": 87.75 "
       "Source: RBI Reference Rate Archive — rbi.org.in → Scripts → ReferenceRateArchive.aspx. "
       "Current stock price and today's USD/INR are auto-fetched from Yahoo Finance — no action needed.")
    ln("Step 5 — EPF",
       "Append new month rows to  data/raw/epf/epf.csv  (see EPF Format section). "
       "Source: EPFO passbook at passbook.epfindia.gov.in")
    ln("Step 6 — NPS",
       "Append new month rows to  data/raw/nps/nps.csv  (see NPS Format section). "
       "Source: NPS portal at npscra.nsdl.co.in or employer NPS nodal office.")
    ln("Step 7 — Run refresh",
       "cd /path/to/portfolio && python3 scripts/refresh.py")
    ln("Step 8 — Review",
       "Open portfolio.xlsx. Check Dashboard: net worth, XIRR, employer concentration. "
       "Check Controls sheet for warnings. Resolve any flagged items.")

    # ── Data File Locations ────────────────────────────────────────────────
    sec("Data File Locations")
    ln("Mutual Fund CAS XLSX",  "data/raw/cas/  ← XLSX preferred; PDFs used only if no XLSX present")
    ln("RSU vests",            "data/raw/rsu/rsu_manual.csv       ← one row per vest event")
    ln("ESPP purchases",       "data/raw/espp/espp_manual.csv     ← one row per purchase event")
    ln("EPF passbook",         "data/raw/epf/epf.csv              ← one row per month")
    ln("NPS statement",        "data/raw/nps/nps.csv              ← one row per month")
    ln("FX rates",             "config/settings.yaml  →  fx_rates section")
    ln("All other config",     "config/settings.yaml, config/accounts.yaml, config/securities.yaml")

    # ── RSU CSV Format ─────────────────────────────────────────────────────
    sec("RSU CSV Format  (data/raw/rsu/rsu_manual.csv)")
    ln("Header (copy exactly)",
       "VestDate,AwardID,AwardDate,GrossShares,WithheldShares,NetShares,FMV_USD,Notes")
    ln("Example row",
       "2025-09-15,A001,2025-04-01,40,15,25,150.00,Q3 vest")
    ln("VestDate",        "YYYY-MM-DD — date shares were delivered to your your broker account  [REQUIRED]")
    ln("AwardID",         "your broker award identifier from lapse PDF  [optional]")
    ln("AwardDate",       "YYYY-MM-DD — original grant date  [optional — leave blank if unknown]")
    ln("GrossShares",     "Total shares vested before tax withholding  [optional]")
    ln("WithheldShares",  "Shares sold by your broker to cover taxes  [optional]")
    ln("NetShares",       "Shares actually received — what lands in your account  [REQUIRED]")
    ln("FMV_USD",         "Fair market value per share in USD on vest date  [REQUIRED]")
    ln("Notes",           "Free text — ignored by parser")
    ln("Cost basis rule", "NetShares × FMV_USD × FX_rate  (perquisite tax is pre-paid via salary TDS)")

    # ── ESPP CSV Format ────────────────────────────────────────────────────
    sec("ESPP CSV Format  (data/raw/espp/espp_manual.csv)")
    ln("Header (copy exactly)",
       "PurchaseDate,Shares,PurchasePrice_USD,PurchaseFMV_USD,OfferingFMV_USD,Notes")
    ln("Example row",
       "2026-02-01,30,85.00,100.00,160.00,")
    ln("PurchaseDate",       "YYYY-MM-DD — ESPP purchase/settlement date  [REQUIRED]")
    ln("Shares",             "Number of shares purchased  [REQUIRED]")
    ln("PurchasePrice_USD",  "Discounted price you actually paid per share  [REQUIRED] — your cost basis")
    ln("PurchaseFMV_USD",    "Market price on purchase date (Acquisition FMV on your broker statement)  [REQUIRED]")
    ln("OfferingFMV_USD",    "Market price on offering start date (Subscription FMV)  [optional]")
    ln("Notes",              "Free text — ignored by parser")
    ln("Cost basis rule",    "Shares × PurchasePrice_USD × FX_rate  (ESPP discount is treated as perquisite)")
    ln("ESPP note",          "If your ESPP uses a multi-month offering period, PurchasePrice_USD and "
                             "PurchaseFMV_USD may be fixed from the offering start date, so two purchases "
                             "within the same offering will show the same values. This is correct.")

    # ── EPF CSV Format ─────────────────────────────────────────────────────
    sec("EPF CSV Format  (data/raw/epf/epf.csv)")
    ln("Header (copy exactly)",
       "Month,EmployeeContribution,EmployerContribution,Interest,ClosingBalance,Notes")
    ln("Example row",
       "2026-03-01,5000,5000,2400,350000,Annual interest credited")
    ln("Month",                 "YYYY-MM-DD — use 1st of the month")
    ln("EmployeeContribution",  "Your contribution that month in INR")
    ln("EmployerContribution",  "Employer's contribution that month in INR")
    ln("Interest",              "Interest credited in INR — typically appears once per year in March")
    ln("ClosingBalance",        "Passbook closing balance for the month in INR  [REQUIRED]")
    ln("Notes",                 "Free text — ignored by parser")
    ln("Dashboard uses",        "Only the latest row's ClosingBalance for the retirement total")
    ln("Source",                "EPFO passbook: passbook.epfindia.gov.in → View Passbook")

    # ── NPS CSV Format ─────────────────────────────────────────────────────
    sec("NPS CSV Format  (data/raw/nps/nps.csv)")
    ln("Header (copy exactly)",
       "Month,EmployeeContribution,EmployerContribution,VoluntaryContribution,ClosingBalance,Scheme,Notes")
    ln("Example row",
       "2026-03-01,2000,2000,0,175000,NPS Tier 1,")
    ln("Month",                  "YYYY-MM-DD — use 1st of the month")
    ln("EmployeeContribution",   "Your mandatory contribution in INR")
    ln("EmployerContribution",   "Employer contribution in INR")
    ln("VoluntaryContribution",  "Any 80CCD(1B) top-up in INR — else 0")
    ln("ClosingBalance",         "Total corpus value (NAV × units) in INR  [REQUIRED]")
    ln("Scheme",                 "e.g.  NPS Tier 1")
    ln("Notes",                  "Free text — ignored by parser")
    ln("Dashboard uses",         "Only the latest row's ClosingBalance for the retirement total")
    ln("Source",                 "NPS portal: npscra.nsdl.co.in → Transaction Statement")

    # ── FX Rates ───────────────────────────────────────────────────────────
    sec("FX Rates  (config/settings.yaml → fx_rates)")
    ln("When needed",   "Add one entry per RSU vest date and per ESPP purchase date")
    ln("Format",        "  \"YYYY-MM-DD\": 87.75   ← under the  fx_rates:  key in settings.yaml")
    ln("Example",       "  \"2025-09-17\": 87.7520   # RSU vest Sep 2025 — RBI reference rate")
    ln("Source",        "RBI Reference Rate Archive: rbi.org.in → Scripts → ReferenceRateArchive.aspx")
    ln("Auto-fetched",  "Current stock price + today's USD/INR fetched automatically from Yahoo Finance "
                        "on every refresh. No manual update needed for the current holding value.")
    ln("Fallback only", "manual_prices.EMPLOYER_STOCK in settings.yaml is used only if Yahoo Finance fails")

    # ── Running the Tool ───────────────────────────────────────────────────
    sec("Running the Tool")
    ln("Full refresh",                   "python3 scripts/refresh.py")
    ln("Force fresh NAV fetch",          "python3 scripts/refresh.py --refresh-nav")
    ln("Integrity check (no rebuild)",   "python3 scripts/validate.py")
    ln("Run tests",                      "python3 -m pytest tests/ -v")
    ln("Copy workbook to Mac",
       "scp user@yourhost:/path/to/portfolio/portfolio.xlsx ~/Desktop/")
