"""Transactions sheet — full ledger of all transactions, newest first."""
from datetime import date as date_type


def write_transactions_sheet(workbook, fmt, data):
    ws = workbook.add_worksheet("Transactions")
    headers = ["TxnID", "Date", "AccountID", "SecurityID", "Type",
               "Units", "PricePerUnit", "NetAmount", "Currency", "FXRate", "NetAmountINR", "Source"]
    widths  = [18,      13,     18,          22,           18,
               12,      14,           14,           10,         10,       16,              22]
    for c, (h, w) in enumerate(zip(headers, widths)):
        ws.set_column(c, c, w)
        ws.write(0, c, h, fmt["header"])
    for r, t in enumerate(
        sorted(data.transactions, key=lambda x: x.txn_date, reverse=True),
        start=1,
    ):
        ws.write(r, 0, t.txn_id, fmt["text"])
        # xlsxwriter needs a datetime; write date as string to avoid type issues
        ws.write(r, 1, t.txn_date.strftime("%d-%b-%Y"), fmt["text"])
        ws.write(r, 2, t.account_id,      fmt["text"])
        ws.write(r, 3, t.security_id,     fmt["text"])
        ws.write(r, 4, t.txn_type,        fmt["text"])
        ws.write(r, 5, t.units,           fmt["number"])
        ws.write(r, 6, t.price_per_unit,  fmt["inr"])
        ws.write(r, 7, t.net_amount,      fmt["inr"])
        ws.write(r, 8, t.currency,        fmt["text"])
        ws.write(r, 9, t.fx_rate_inr,     fmt["number"])
        ws.write(r, 10, t.net_amount_inr, fmt["inr"])
        ws.write(r, 11, t.source_file,    fmt["text"])
