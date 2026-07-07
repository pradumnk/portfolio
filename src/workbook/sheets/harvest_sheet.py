"""Harvest Optimiser sheet — FIFO-aware security-level sell recommendations."""


def write_harvest_sheet(workbook, fmt, data):
    ws = workbook.add_worksheet("Harvest Optimiser")
    hp = getattr(data, "harvest_plan", None)

    row = 0

    if hp is None:
        ws.write(row, 0, "No harvest plan available. Run /refresh first.", fmt["text"])
        return

    ws.set_column(0, 0, 22)
    ws.set_column(1, 1, 14)
    ws.set_column(2, 2, 10)
    ws.set_column(3, 3, 28)
    ws.set_column(4, 4, 14)
    ws.set_column(5, 7, 18)

    ws.write(row, 0, f"Tax Harvest Optimiser — FY {hp.fy}", fmt["header"])
    row += 2

    # Summary table
    summary = [
        ("Realised LTCG so far",     hp.realised_ltcg_so_far),
        ("LTCG exemption limit",     hp.ltcg_exemption_limit),
        ("Exemption remaining",      hp.exemption_remaining),
        ("Total harvestable loss",   hp.total_harvestable_loss),
        ("Net taxable after harvest", hp.net_taxable_after_harvest),
    ]
    for label, value in summary:
        ws.write(row, 0, label, fmt["text"])
        ws.write(row, 1, value, fmt["inr"])
        row += 1

    row += 1

    # ── Section 1: LTCG Exemption Utilisation (most actionable) ───
    gain_harvests = getattr(hp, "gain_harvests", [])
    if gain_harvests:
        ws.write(row, 0, "LTCG Exemption Utilisation — Sell & Rebuy", fmt["header"])
        row += 1
        ws.write(row, 0,
                 f"Exemption remaining: {hp.exemption_remaining:,.0f} of {hp.ltcg_exemption_limit:,.0f}. "
                 "Sell these profitable LTCG holdings and rebuy immediately to book gains tax-free.",
                 fmt["text"])
        row += 2

        headers = ["Security", "Units to Sell", "FIFO Lots", "Date Range",
                   "Tax Category", "Book Cost (INR)", "Market Value (INR)", "Bookable Gain (INR)"]
        for c, h in enumerate(headers):
            ws.write(row, c, h, fmt["header"])
        row += 1

        total_gain = 0.0
        for c in gain_harvests:
            if c.buy_date_oldest == c.buy_date_newest:
                date_range = c.buy_date_oldest.strftime("%d-%b-%Y")
            else:
                date_range = f"{c.buy_date_oldest.strftime('%d-%b-%Y')} to {c.buy_date_newest.strftime('%d-%b-%Y')}"

            ws.write(row, 0, c.security_id,          fmt["text"])
            ws.write(row, 1, c.units_to_sell,        fmt["number"])
            ws.write(row, 2, f"{c.num_lots} lot{'s' if c.num_lots > 1 else ''}", fmt["text"])
            ws.write(row, 3, date_range,             fmt["text"])
            ws.write(row, 4, c.tax_category,         fmt["text"])
            ws.write(row, 5, c.book_cost,            fmt["inr"])
            ws.write(row, 6, c.current_value,        fmt["inr"])
            ws.write(row, 7, c.net_pnl,              fmt["good"])
            total_gain += c.net_pnl
            row += 1

        ws.write(row, 6, "Total bookable LTCG:", fmt["header"])
        ws.write(row, 7, total_gain,             fmt["inr"])
        row += 1
        ws.write(row, 0,
                 f"Tax saved: up to {total_gain * 0.125:,.0f} (12.5% LTCG tax avoided). "
                 "No wash sale rule in India — rebuy immediately after selling.",
                 fmt["text"])
        row += 2
    elif hp.exemption_remaining > 0:
        ws.write(row, 0, "LTCG Exemption Utilisation", fmt["header"])
        row += 1
        ws.write(row, 0,
                 f"Exemption remaining: {hp.exemption_remaining:,.0f}. "
                 "No LTCG lots with unrealised gains available for exemption utilisation.",
                 fmt["text"])
        row += 2

    # ── Section 2: Loss Harvesting ────────────────────────────────
    if not hp.recommended_sells:
        ws.write(row, 0, "No harvest candidates — no securities with net FIFO loss.", fmt["text"])
        row += 1
    else:
        action = hp.realised_ltcg_so_far > hp.ltcg_exemption_limit
        status = "ACTION REQUIRED — sell to reduce tax liability" if action else "PROACTIVE — no taxable LTCG yet, shown for awareness"
        status_fmt = fmt["warning"] if action else fmt["good"]
        ws.write(row, 0, "Loss Harvesting — Offset Realised Gains", fmt["header"])
        row += 1
        ws.write(row, 0, status, status_fmt)
        row += 1
        ws.write(row, 0, "FIFO-compliant: selling these units will redeem oldest lots first.", fmt["text"])
        row += 2

        headers = ["Security", "Units to Sell", "FIFO Lots", "Date Range",
                   "Tax Category", "Book Cost (INR)", "Market Value (INR)", "Net P&L (INR)"]
        for c, h in enumerate(headers):
            ws.write(row, c, h, fmt["header"])
        row += 1

        total_pnl = 0.0
        for c in hp.recommended_sells:
            if c.buy_date_oldest == c.buy_date_newest:
                date_range = c.buy_date_oldest.strftime("%d-%b-%Y")
            else:
                date_range = f"{c.buy_date_oldest.strftime('%d-%b-%Y')} to {c.buy_date_newest.strftime('%d-%b-%Y')}"

            ws.write(row, 0, c.security_id,          fmt["text"])
            ws.write(row, 1, c.units_to_sell,        fmt["number"])
            ws.write(row, 2, f"{c.num_lots} lot{'s' if c.num_lots > 1 else ''}", fmt["text"])
            ws.write(row, 3, date_range,             fmt["text"])
            ws.write(row, 4, c.tax_category,         fmt["text"])
            ws.write(row, 5, c.book_cost,            fmt["inr"])
            ws.write(row, 6, c.current_value,        fmt["inr"])
            ws.write(row, 7, c.net_pnl,              fmt["warning"])
            total_pnl += c.net_pnl
            row += 1

        # Totals row
        ws.write(row, 6, "Total loss:", fmt["header"])
        ws.write(row, 7, total_pnl,    fmt["inr"])
        row += 2

    # Warnings
    if hp.warnings:
        ws.write(row, 0, "Notes", fmt["header"])
        row += 1
        for w in hp.warnings:
            ws.write(row, 0, w, fmt["text"])
            row += 1
