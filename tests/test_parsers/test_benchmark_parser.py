from datetime import date
import openpyxl
from src.parsers.benchmark_parser import parse_benchmark


def _create_xlsx(path, rows):
    """Create XLSX with given header + data rows."""
    wb = openpyxl.Workbook()
    ws = wb.active
    for row in rows:
        ws.append(row)
    wb.save(path)
    wb.close()


def test_single_file_parsed(tmp_path):
    bdir = tmp_path / "benchmarks"
    bdir.mkdir()
    _create_xlsx(bdir / "NIFTY_50_2024.xlsx", [
        ["Date", "Open", "High", "Low", "Close"],
        [date(2024, 1, 2), 21000, 21100, 20900, 21050],
        [date(2024, 1, 3), 21050, 21200, 21000, 21150],
    ])
    result = parse_benchmark("NIFTY_50", str(bdir))
    assert len(result) == 2
    assert result[0].date == date(2024, 1, 2)
    assert result[0].close_value == 21050.0
    assert result[0].benchmark_name == "NIFTY_50"


def test_multiple_files_merged_and_deduped(tmp_path):
    bdir = tmp_path / "benchmarks"
    bdir.mkdir()
    _create_xlsx(bdir / "NIFTY_50_2024-A.xlsx", [
        ["Date", "Open", "High", "Low", "Close"],
        [date(2024, 1, 2), 21000, 21100, 20900, 21050],
        [date(2024, 1, 3), 21050, 21200, 21000, 21100],
    ])
    _create_xlsx(bdir / "NIFTY_50_2024-B.xlsx", [
        ["Date", "Open", "High", "Low", "Close"],
        [date(2024, 1, 3), 21050, 21200, 21000, 21150],  # overwrites
        [date(2024, 1, 4), 21150, 21300, 21100, 21250],
    ])
    result = parse_benchmark("NIFTY_50", str(bdir))
    assert len(result) == 3
    jan3 = next(r for r in result if r.date == date(2024, 1, 3))
    assert jan3.close_value == 21150.0


def test_missing_files_returns_empty(tmp_path):
    bdir = tmp_path / "benchmarks"
    bdir.mkdir()
    assert parse_benchmark("NONEXISTENT", str(bdir)) == []


def test_string_dates_parsed(tmp_path):
    bdir = tmp_path / "benchmarks"
    bdir.mkdir()
    _create_xlsx(bdir / "NIFTY_50_2024.xlsx", [
        ["Date", "Open", "High", "Low", "Close"],
        ["02-01-2024", 21000, 21100, 20900, 21050],
        ["03 Jan 2024", 21050, 21200, 21000, 21150],
    ])
    result = parse_benchmark("NIFTY_50", str(bdir))
    assert len(result) == 2
    assert result[0].date == date(2024, 1, 2)


def test_csv_file_parsed(tmp_path):
    """NSE CSV with BOM, spaces in header, dd-MMM-yyyy dates."""
    bdir = tmp_path / "benchmarks"
    bdir.mkdir()
    csv_path = bdir / "NIFTY 500-01-04-2025-to-31-03-2026.csv"
    csv_path.write_text(
        "\ufeffDate ,Open ,High ,Low ,Close ,Shares Traded\n"
        "30-Mar-2026,20762.35,20889.25,20490.45,20528.05,3579355980\n"
        "27-Mar-2026,21357.35,21364.35,21007.15,21020.15,3575019852\n"
    )
    result = parse_benchmark("NIFTY 500", str(bdir))
    assert len(result) == 2
    assert result[0].close_value == 21020.15
    assert result[1].close_value == 20528.05
