"""Controls sheet — portfolio integrity warnings."""


def write_controls_sheet(workbook, fmt, data):
    ws = workbook.add_worksheet("Controls")
    ws.set_column(0, 0, 80)
    ws.write(0, 0, "Portfolio Integrity Warnings", fmt["header"])
    if not data.warnings:
        ws.write(1, 0, "No warnings — portfolio data is clean.", fmt["good"])
    else:
        for r, warning in enumerate(data.warnings, start=1):
            ws.write(r, 0, warning, fmt["warning"])
