"""Holdings sheet — current portfolio holdings with unrealized P&L."""
import math


def write_holdings_sheet(workbook, fmt, data):
    ws = workbook.add_worksheet("Holdings")
    headers = ["AccountID", "SecurityID", "Units", "AvgCostINR", "PriceINR",
               "ValueINR", "BookCostINR", "UnrealizedGainINR", "AssetClass",
               "EmployerStock", "Liquidity", "FundXIRR"]
    widths = [18, 22, 14, 14, 14, 16, 16, 18, 16, 13, 12, 12]
    for c, (h, w) in enumerate(zip(headers, widths)):
        ws.set_column(c, c, w)
        ws.write(0, c, h, fmt["header"])
    fund_xirrs = getattr(data, "fund_xirrs", {})
    for r, h in enumerate(data.holdings, start=1):
        gain_fmt = fmt["good"] if h.unrealized_gain_inr >= 0 else fmt["danger"]
        ws.write(r, 0,  h.account_id,         fmt["text"])
        ws.write(r, 1,  h.security_id,         fmt["text"])
        ws.write(r, 2,  h.current_units,       fmt["number"])
        ws.write(r, 3,  h.average_cost_inr,    fmt["inr"])
        ws.write(r, 4,  h.current_price_inr,   fmt["inr"])
        ws.write(r, 5,  h.current_value_inr,   fmt["inr"])
        ws.write(r, 6,  h.book_cost_inr,       fmt["inr"])
        ws.write(r, 7,  h.unrealized_gain_inr, gain_fmt)
        ws.write(r, 8,  h.asset_class,         fmt["text"])
        ws.write(r, 9,  "Yes" if h.employer_stock else "No", fmt["text"])
        ws.write(r, 10, h.liquidity_bucket,    fmt["text"])
        xirr = fund_xirrs.get(h.security_id)
        if xirr is not None and not math.isnan(xirr):
            ws.write(r, 11, xirr, fmt["percent"])
        else:
            ws.write(r, 11, "", fmt["text"])
