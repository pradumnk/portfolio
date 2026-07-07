"""Allocation sheet — current vs target weights with drift and rebalance flags."""


def write_allocation_sheet(workbook, fmt, data):
    ws = workbook.add_worksheet("Allocation")
    headers = ["AssetClass", "ValueINR", "CurrentWeight", "TargetWeight",
               "Drift", "RebalanceFlag", "TargetValueINR", "RebalanceINR"]
    widths = [20, 18, 15, 14, 12, 15, 18, 16]
    for c, (h, w) in enumerate(zip(headers, widths)):
        ws.set_column(c, c, w)
        ws.write(0, c, h, fmt["header"])
    for r, row in enumerate(data.allocation, start=1):
        df = fmt["warning"] if row.rebalance_flag else fmt["text"]
        ws.write(r, 0, row.asset_class,       fmt["text"])
        ws.write(r, 1, row.current_value_inr,  fmt["inr"])
        ws.write(r, 2, row.current_weight,     fmt["percent"])
        ws.write(r, 3, row.target_weight,      fmt["percent"])
        ws.write(r, 4, row.drift,              df)
        ws.write(r, 5, "YES" if row.rebalance_flag else "", df)
        rebal = data.rebalance.get(row.asset_class, {})
        ws.write(r, 6, rebal.get("target_value", 0), fmt["inr"])
        delta = rebal.get("delta", 0)
        delta_fmt = fmt["good"] if delta >= 0 else fmt["danger"]
        ws.write(r, 7, delta, delta_fmt if delta != 0 else fmt["text"])
