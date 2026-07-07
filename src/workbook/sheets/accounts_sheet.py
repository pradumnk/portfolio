"""Accounts sheet — one row per account from accounts.yaml."""


def write_accounts_sheet(workbook, fmt, data):
    ws = workbook.add_worksheet("Accounts")
    headers = ["AccountID", "Name", "Type", "Institution", "Owner", "Country", "Currency", "Liquidity"]
    widths  = [18,          30,     15,     18,            10,      8,         10,         12]
    for c, (h, w) in enumerate(zip(headers, widths)):
        ws.set_column(c, c, w)
        ws.write(0, c, h, fmt["header"])
    for r, acc in enumerate(data.accounts.values(), start=1):
        for c, val in enumerate([
            acc.id, acc.name, acc.type, acc.institution,
            acc.owner, acc.country, acc.currency, acc.liquidity,
        ]):
            ws.write(r, c, val, fmt["text"])
