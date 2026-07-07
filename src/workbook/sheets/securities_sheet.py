"""Securities sheet — one row per security from securities.yaml."""


def write_securities_sheet(workbook, fmt, data):
    ws = workbook.add_worksheet("Securities")
    headers = ["SecurityID", "Name", "Type", "AssetClass", "SubAssetClass",
               "Geography",  "EmployerStock", "Liquidity", "ISIN", "Ticker", "Benchmark"]
    widths  = [20,           40,     18,      18,           18,
               10,           13,             12,          16,     12,       12]
    for c, (h, w) in enumerate(zip(headers, widths)):
        ws.set_column(c, c, w)
        ws.write(0, c, h, fmt["header"])
    for r, sec in enumerate(data.securities.values(), start=1):
        for c, val in enumerate([
            sec.id, sec.name, sec.type, sec.asset_class, sec.sub_asset_class,
            sec.geography,
            "Yes" if sec.employer_stock else "No",
            sec.liquidity,
            sec.isin      or "",
            sec.ticker    or "",
            sec.benchmark or "",
        ]):
            ws.write(r, c, val, fmt["text"])
