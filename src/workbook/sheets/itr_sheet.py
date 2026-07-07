"""ITR Schedule CG sheet — per-FY capital gains by ITR schedule."""


def write_itr_sheet(workbook, fmt, data):
    ws = workbook.add_worksheet("ITR Schedule CG")
    report = getattr(data, "capital_gains_report", None)
    if not report or not report.fy_reports:
        ws.write(0, 0, "No realised capital gains.", fmt["text"])
        return

    # Year-over-year summary table at top
    summary_headers = ["FY", "Realised Gain", "Realised Loss", "Net", "LTCG Exemption", "Net Taxable"]
    widths = [12, 16, 16, 16, 16, 16]
    for c, (h, w) in enumerate(zip(summary_headers, widths)):
        ws.set_column(c, c, w)
        ws.write(0, c, h, fmt["header"])

    for r, fy_rep in enumerate(reversed(report.fy_reports), start=1):
        ws.write(r, 0, fy_rep.fy, fmt["text"])
        ws.write(r, 1, fy_rep.total_realised_gain, fmt["inr"])
        ws.write(r, 2, fy_rep.total_realised_loss, fmt["inr"])
        ws.write(r, 3, fy_rep.net_realised, fmt["inr"])
        ws.write(r, 4, fy_rep.ltcg_exemption_used, fmt["inr"])
        ws.write(r, 5, fy_rep.net_taxable_ltcg, fmt["inr"])

    # Detail sections per FY
    row = len(report.fy_reports) + 3
    detail_headers = ["Security", "Buy Date", "Sell Date", "Qty", "Cost", "Proceeds", "Gain/Loss"]

    for fy_rep in reversed(report.fy_reports):
        schedules = [
            ("Schedule 111A — India Equity STCG", fy_rep.schedule_111a),
            ("Schedule 112A — India Equity LTCG", fy_rep.schedule_112a),
            ("Foreign Equity STCG", fy_rep.schedule_foreign_stcg),
            ("Foreign Equity LTCG", fy_rep.schedule_foreign_ltcg),
            ("Debt", fy_rep.schedule_debt),
        ]

        ws.write(row, 0, f"ITR Capital Gains — FY {fy_rep.fy}", fmt["header"])
        row += 1

        for sched_name, gains in schedules:
            if not gains:
                continue
            ws.write(row, 0, sched_name, fmt["header"])
            row += 1
            for c, h in enumerate(detail_headers):
                ws.write(row, c, h, fmt["header"])
            row += 1
            for g in gains:
                ws.write(row, 0, g.security_id, fmt["text"])
                ws.write(row, 1, g.buy_date.isoformat(), fmt["text"])
                ws.write(row, 2, g.sell_date.isoformat(), fmt["text"])
                ws.write(row, 3, g.quantity, fmt["number"])
                ws.write(row, 4, g.cost_basis, fmt["inr"])
                ws.write(row, 5, g.sale_proceeds, fmt["inr"])
                ws.write(row, 6, g.gain_loss, fmt["inr"])
                row += 1
            subtotal = sum(g.gain_loss for g in gains)
            ws.write(row, 5, "Subtotal:", fmt["text"])
            ws.write(row, 6, subtotal, fmt["inr"])
            row += 2

        row += 1
