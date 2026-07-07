"""History sheet — net worth snapshots over time with line chart."""


def write_history_sheet(workbook, fmt, data):
    ws = workbook.add_worksheet("History")
    headers = ["Date", "NetWorth", "Investable", "Retirement",
               "EmployerStockValue", "IndiaXIRR", "USXIRR"]
    widths = [14, 16, 16, 16, 18, 12, 12]
    for c, (h, w) in enumerate(zip(headers, widths)):
        ws.set_column(c, c, w)
        ws.write(0, c, h, fmt["header"])
    for r, row in enumerate(data.history_snapshots, start=1):
        ws.write(r, 0, row.get("Date", ""), fmt["text"])
        for c, key in enumerate(["NetWorth", "Investable", "Retirement", "EmployerStockValue"], start=1):
            val = row.get(key, "")
            ws.write(r, c, float(val) if val else 0, fmt["inr"])
        for c, key in enumerate(["IndiaXIRR", "USXIRR"], start=5):
            val = row.get(key, "")
            if val:
                ws.write(r, c, float(val), fmt["percent"])
            else:
                ws.write(r, c, "", fmt["text"])
    # Line chart
    num_rows = len(data.history_snapshots)
    if num_rows > 1:
        chart = workbook.add_chart({"type": "line"})
        chart.add_series({
            "name": "Net Worth",
            "categories": ["History", 1, 0, num_rows, 0],
            "values":     ["History", 1, 1, num_rows, 1],
        })
        chart.set_title({"name": "Net Worth Over Time"})
        chart.set_y_axis({"num_format": "#,##0"})
        chart.set_size({"width": 720, "height": 400})
        ws.insert_chart(num_rows + 3, 0, chart)
