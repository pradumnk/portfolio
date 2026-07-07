"""Income sheet — dividends, FD interest, bond coupons by FY."""


def write_income_sheet(workbook, fmt, data):
    ws = workbook.add_worksheet("Income")
    headers = ["FY", "Source Type", "Security / Instrument", "Amount"]
    widths = [12, 16, 30, 16]
    for c, (h, w) in enumerate(zip(headers, widths)):
        ws.set_column(c, c, w)
        ws.write(0, c, h, fmt["header"])

    for r, row in enumerate(data.income_rows, start=1):
        ws.write(r, 0, row.fy, fmt["text"])
        ws.write(r, 1, row.source_type, fmt["text"])
        ws.write(r, 2, row.security_id, fmt["text"])
        ws.write(r, 3, row.amount, fmt["inr"])
