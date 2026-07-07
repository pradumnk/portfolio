from pathlib import Path
from bot.file_detector import detect_file_type, FileType, generate_filename


def test_detect_cas_xlsx(tmp_path):
    f = tmp_path / "test.xlsx"
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Folio", "AMC", "Scheme"])
    wb.save(f)
    assert detect_file_type(str(f)) == FileType.CAS_XLSX


def test_detect_cas_pdf(tmp_path):
    f = tmp_path / "test.pdf"
    f.write_bytes(b"%PDF-1.4 fake")
    assert detect_file_type(str(f)) == FileType.CAS_PDF


def test_detect_kite_csv(tmp_path):
    f = tmp_path / "tradebook.csv"
    f.write_text("trade_date,symbol,exchange,segment,trade_type,quantity,price,order_id\n"
                 "2025-03-10,RELIANCE,NSE,EQ,buy,10,2450.50,ORD001\n")
    assert detect_file_type(str(f)) == FileType.KITE_TRADEBOOK


def test_detect_epf_csv(tmp_path):
    f = tmp_path / "epf.csv"
    f.write_text("Month,EmployeeContribution,EmployerContribution,Interest,ClosingBalance,Notes\n"
                 "2026-06-01,10000,10000,0,100000,\n")
    assert detect_file_type(str(f)) == FileType.EPF


def test_detect_nps_csv(tmp_path):
    f = tmp_path / "nps.csv"
    f.write_text("Month,EmployeeContribution,EmployerContribution,VoluntaryContribution,"
                 "ClosingBalance,Scheme,Notes,NAV,Units,CumulativeUnits\n"
                 "2026-06-01,5000,0,0,350000,NPS_EQ_01,auto,50.00,200.00,7000.00\n")
    assert detect_file_type(str(f)) == FileType.NPS


def test_detect_nps_csv_minimal(tmp_path):
    """NPS without NAV columns (before cron adds them)."""
    f = tmp_path / "nps.csv"
    f.write_text("Month,EmployeeContribution,EmployerContribution,VoluntaryContribution,"
                 "ClosingBalance,Scheme,Notes\n"
                 "2026-06-01,5000,0,0,5000,NPS Tier 1,\n")
    assert detect_file_type(str(f)) == FileType.NPS


def test_detect_rsu_csv(tmp_path):
    f = tmp_path / "rsu.csv"
    f.write_text("VestDate,AwardID,AwardDate,GrossShares,WithheldShares,NetShares,FMV_USD,Notes\n"
                 "2025-09-17,A001,2024-01-01,100,37,63,130.50,\n")
    assert detect_file_type(str(f)) == FileType.RSU


def test_detect_espp_csv(tmp_path):
    f = tmp_path / "espp.csv"
    f.write_text("PurchaseDate,Shares,PurchasePrice_USD,PurchaseFMV_USD,OfferingFMV_USD,Notes\n"
                 "2025-02-01,15,110.50,130.00,125.00,\n")
    assert detect_file_type(str(f)) == FileType.ESPP


def test_detect_benchmark_csv(tmp_path):
    f = tmp_path / "nifty.csv"
    f.write_text("Date,Close\n2026-06-01,22500.50\n")
    assert detect_file_type(str(f)) == FileType.BENCHMARK


def test_detect_unknown(tmp_path):
    f = tmp_path / "random.csv"
    f.write_text("col1,col2,col3\na,b,c\n")
    assert detect_file_type(str(f)) is None


def test_generate_filename_kite():
    name = generate_filename(FileType.KITE_TRADEBOOK, "tradebook-FY26.csv")
    assert name == "tradebook-FY26.csv"


def test_generate_filename_cas_xlsx():
    name = generate_filename(FileType.CAS_XLSX, "CAS.xlsx")
    assert name.startswith("CAS_MFCentral_")
    assert name.endswith(".xlsx")
