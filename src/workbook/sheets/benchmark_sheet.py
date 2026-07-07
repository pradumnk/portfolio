"""Benchmark sheet — per-fund benchmark comparison."""
import math


def write_benchmark_sheet(workbook, fmt, data):
    ws = workbook.add_worksheet("Benchmark")
    headers = ["Fund", "FundXIRR", "BenchmarkIndex", "BenchmarkXIRR", "Alpha"]
    widths = [24, 12, 24, 14, 12]
    for c, (h, w) in enumerate(zip(headers, widths)):
        ws.set_column(c, c, w)
        ws.write(0, c, h, fmt["header"])
    for r, fb in enumerate(getattr(data, "fund_benchmarks", []), start=1):
        alpha = fb.get("alpha", 0)
        is_nan = isinstance(alpha, float) and math.isnan(alpha)
        alpha_fmt = fmt["text"] if is_nan else (fmt["good"] if alpha >= 0 else fmt["danger"])
        ws.write(r, 0, fb["security_id"],    fmt["text"])
        ws.write(r, 1, fb["fund_xirr"],      fmt["percent"])
        ws.write(r, 2, fb["benchmark_name"],  fmt["text"])
        ws.write(r, 3, fb["benchmark_xirr"],  fmt["percent"])
        if is_nan:
            ws.write(r, 4, "", fmt["text"])
        else:
            ws.write(r, 4, alpha, alpha_fmt)
