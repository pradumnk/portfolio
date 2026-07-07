"""Lots sheet — all open lots sorted by open date."""


def write_lots_sheet(workbook, fmt, data):
    ws = workbook.add_worksheet("Lots")
    headers = ["LotID", "AccountID", "SecurityID", "OpenDate", "OpenUnits",
               "RemainingUnits", "CostPerUnitINR", "BookCostINR", "LotType", "Vested"]
    widths  = [18,      18,          22,            13,           14,
               14,              16,              16,           14,         8]
    for c, (h, w) in enumerate(zip(headers, widths)):
        ws.set_column(c, c, w)
        ws.write(0, c, h, fmt["header"])
    open_lots = sorted(
        [l for l in data.lots if l.remaining_units > 0],
        key=lambda l: l.open_date,
    )
    for r, lot in enumerate(open_lots, start=1):
        ws.write(r, 0, lot.lot_id,   fmt["text"])
        ws.write(r, 1, lot.account_id,  fmt["text"])
        ws.write(r, 2, lot.security_id, fmt["text"])
        ws.write(r, 3, lot.open_date.strftime("%d-%b-%Y"), fmt["text"])
        ws.write(r, 4, lot.open_units,      fmt["number"])
        ws.write(r, 5, lot.remaining_units, fmt["number"])
        ws.write(r, 6, lot.cost_per_unit_inr, fmt["inr"])
        ws.write(r, 7, lot.remaining_units * lot.cost_per_unit_inr, fmt["inr"])
        ws.write(r, 8, lot.lot_type, fmt["text"])
        ws.write(r, 9, "Yes" if lot.vested_flag else "No", fmt["text"])
