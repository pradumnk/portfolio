"""Prices sheet — latest price per security."""


def write_prices_sheet(workbook, fmt, data):
    ws = workbook.add_worksheet("Prices")
    headers = ["SecurityID", "PriceDate", "Price", "Currency", "FXRateINR", "PriceINR", "Source"]
    widths  = [22,           13,           14,      10,          12,           14,          10]
    for c, (h, w) in enumerate(zip(headers, widths)):
        ws.set_column(c, c, w)
        ws.write(0, c, h, fmt["header"])
    for r, p in enumerate(sorted(data.prices, key=lambda x: x.security_id), start=1):
        ws.write(r, 0, p.security_id, fmt["text"])
        ws.write(r, 1, p.price_date.strftime("%d-%b-%Y"), fmt["text"])
        ws.write(r, 2, p.price,        fmt["inr"])
        ws.write(r, 3, p.currency,     fmt["text"])
        ws.write(r, 4, p.fx_rate_inr,  fmt["number"])
        ws.write(r, 5, p.price_inr,    fmt["inr"])
        ws.write(r, 6, p.source,       fmt["text"])
