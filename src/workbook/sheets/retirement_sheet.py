"""Retirement sheet — EPF and NPS monthly snapshots."""


def write_retirement_sheet(workbook, fmt, data):
    ws = workbook.add_worksheet("Retirement")
    headers = ["Month", "AccountID", "EmployeeContrib", "EmployerContrib",
               "InterestOrReturns", "ClosingBalance", "Notes"]
    widths  = [13,      14,          16,                16,
               18,                  18,               30]
    for c, (h, w) in enumerate(zip(headers, widths)):
        ws.set_column(c, c, w)
        ws.write(0, c, h, fmt["header"])
    for r, s in enumerate(
        sorted(data.retirement_snapshots, key=lambda x: (x.month, x.account_id), reverse=True),
        start=1,
    ):
        ws.write(r, 0, s.month.strftime("%d-%b-%Y"),  fmt["text"])
        ws.write(r, 1, s.account_id,                  fmt["text"])
        ws.write(r, 2, s.employee_contribution,        fmt["inr"])
        ws.write(r, 3, s.employer_contribution,        fmt["inr"])
        ws.write(r, 4, s.interest_or_returns,          fmt["inr"])
        ws.write(r, 5, s.closing_balance,              fmt["inr"])
        ws.write(r, 6, s.notes or "",                  fmt["text"])
