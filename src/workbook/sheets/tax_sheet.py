"""Tax sheet — open lots classified as STCG or LTCG."""


def write_tax_sheet(workbook, fmt, data):
    ws = workbook.add_worksheet("Tax")
    headers = ["LotID", "SecurityID", "OpenDate", "RemainingUnits",
               "CostPerUnitINR", "BookCostINR", "HoldingMonths", "TaxCategory", "AssetClass"]
    widths  = [18,      22,           13,          14,
               16,              16,           14,             12,           16]
    for c, (h, w) in enumerate(zip(headers, widths)):
        ws.set_column(c, c, w)
        ws.write(0, c, h, fmt["header"])
    for r, t in enumerate(
        sorted(data.tax_lots, key=lambda x: (x["asset_class"], x["open_date"])),
        start=1,
    ):
        cat_fmt = fmt["warning"] if t["tax_category"] == "STCG" else fmt["good"]
        ws.write(r, 0, t["lot_id"],            fmt["text"])
        ws.write(r, 1, t["security_id"],        fmt["text"])
        ws.write(r, 2, t["open_date"].strftime("%d-%b-%Y"), fmt["text"])
        ws.write(r, 3, t["remaining_units"],    fmt["number"])
        ws.write(r, 4, t["cost_per_unit_inr"],  fmt["inr"])
        ws.write(r, 5, t["book_cost_inr"],      fmt["inr"])
        ws.write(r, 6, t["holding_months"],     fmt["text"])
        ws.write(r, 7, t["tax_category"],       cat_fmt)
        ws.write(r, 8, t["asset_class"],        fmt["text"])
