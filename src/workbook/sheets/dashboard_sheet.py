"""Dashboard sheet — summary cards + allocation table + top 5 holdings."""


def write_dashboard_sheet(workbook, fmt, data):
    ws = workbook.add_worksheet("Dashboard")
    ws.set_column(0, 0, 28)
    ws.set_column(1, 1, 22)
    ws.set_column(2, 2, 28)
    ws.set_column(3, 3, 22)

    liquid_value = sum(h.current_value_inr for h in data.holdings if h.liquidity_bucket == "Liquid")
    ret_holding  = sum(h.current_value_inr for h in data.holdings if h.liquidity_bucket == "Retirement")

    latest_ret: dict = {}
    for snap in sorted(data.retirement_snapshots, key=lambda s: s.month):
        latest_ret[snap.account_id] = snap.closing_balance
    retirement_total = ret_holding + sum(latest_ret.values())
    total_net_worth  = liquid_value + retirement_total

    employer_value = sum(h.current_value_inr for h in data.holdings if h.employer_stock)
    employer_pct   = employer_value / total_net_worth if total_net_worth else 0.0
    xirr_india = data.xirr_india if data.xirr_india == data.xirr_india else 0.0  # nan guard
    xirr_us    = data.xirr_us   if data.xirr_us   == data.xirr_us   else 0.0
    weighted_bm = getattr(data, 'weighted_benchmark_xirr', float('nan'))
    weighted_bm = weighted_bm if weighted_bm == weighted_bm else 0.0  # nan guard
    weighted_alpha = getattr(data, 'weighted_alpha', float('nan'))
    weighted_alpha = weighted_alpha if weighted_alpha == weighted_alpha else 0.0

    # Title row
    ws.merge_range(0, 0, 0, 1, "PORTFOLIO DASHBOARD", fmt["header"])
    ws.write(0, 2, str(data.as_of_date), fmt["header"])
    warn_fmt = fmt["warning"] if data.warnings else fmt["good"]
    ws.write(0, 3, f"{len(data.warnings)} warning(s)", warn_fmt)

    # Summary cards (row 2 onwards)
    row = 2
    cards = [
        ("Total Net Worth (INR)",      total_net_worth, "card_value",     False),
        ("Investable Assets (INR)",    liquid_value,    "card_value",     False),
        ("Retirement Corpus (INR)",    retirement_total,"card_value",     False),
        ("Employer Concentration",     employer_pct,    "card_value_pct", employer_pct > 0.10),
        ("XIRR — India (MF + Debt)",  xirr_india,      "card_value_pct", False),
        ("XIRR — US (RSU + ESPP)",    xirr_us,         "card_value_pct", False),
        ("Weighted Benchmark (India)", weighted_bm,    "card_value_pct", False),
        ("Alpha (India)",              weighted_alpha,  "card_value_pct", weighted_alpha < 0),
    ]
    for i, (title, value, val_key, is_danger) in enumerate(cards):
        r = row + (i * 3)
        ws.write(r, 0, title, fmt["card_title"])
        cell_fmt = fmt["danger"] if is_danger else fmt[val_key]
        ws.write(r + 1, 0, value, cell_fmt)

    # Asset allocation table
    row += len(cards) * 3 + 2
    ws.write(row, 0, "Asset Allocation", fmt["subheader"])
    ws.write(row, 1, "Current",          fmt["subheader"])
    ws.write(row, 2, "Target",           fmt["subheader"])
    ws.write(row, 3, "Drift",            fmt["subheader"])
    for i, alloc in enumerate(data.allocation, start=1):
        df = fmt["warning"] if alloc.rebalance_flag else fmt["text"]
        ws.write(row + i, 0, alloc.asset_class,    fmt["text"])
        ws.write(row + i, 1, alloc.current_weight, fmt["percent"])
        ws.write(row + i, 2, alloc.target_weight,  fmt["percent"])
        ws.write(row + i, 3, alloc.drift,          df)

    # Top 5 holdings
    row += len(data.allocation) + 3
    ws.write(row, 0, "Top 5 Holdings", fmt["subheader"])
    ws.write(row, 1, "Value (INR)",    fmt["subheader"])
    ws.write(row, 2, "Asset Class",    fmt["subheader"])
    top5 = sorted(data.holdings, key=lambda h: -h.current_value_inr)[:5]
    for i, h in enumerate(top5, start=1):
        ws.write(row + i, 0, h.security_id,      fmt["text"])
        ws.write(row + i, 1, h.current_value_inr, fmt["inr"])
        ws.write(row + i, 2, h.asset_class,       fmt["text"])
