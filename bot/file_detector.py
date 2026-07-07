"""Auto-detect uploaded file type from extension and column headers.

Public API:
  detect_file_type(file_path) -> FileType | None
  detect_from_caption(caption) -> FileType | None
  generate_filename(file_type, original_name) -> str
  FileType enum
  SAVE_PATHS dict
"""
import csv
from datetime import date
from enum import Enum
from pathlib import Path


class FileType(Enum):
    CAS_XLSX = "CAS XLSX"
    CAS_PDF = "CAS PDF"
    KITE_TRADEBOOK = "Kite Tradebook"
    RSU = "RSU Export"
    ESPP = "ESPP Export"
    EPF = "EPF Statement"
    NPS = "NPS Statement"
    BENCHMARK = "Benchmark Index"
    PPF = "PPF Statement"
    FD = "FD Details"
    BOND = "Bond Details"


SAVE_PATHS = {
    FileType.CAS_XLSX: "cas",
    FileType.CAS_PDF: "cas",
    FileType.KITE_TRADEBOOK: "stocks",
    FileType.RSU: "rsu",
    FileType.ESPP: "espp",
    FileType.EPF: "epf",
    FileType.NPS: "nps",
    FileType.BENCHMARK: "benchmarks",
    FileType.PPF: "ppf",
    FileType.FD: "fd",
    FileType.BOND: "bonds",
}

# Caption keywords -> FileType
CAPTION_MAP = {
    "cas": FileType.CAS_XLSX,
    "stocks": FileType.KITE_TRADEBOOK,
    "kite": FileType.KITE_TRADEBOOK,
    "rsu": FileType.RSU,
    "espp": FileType.ESPP,
    "epf": FileType.EPF,
    "nps": FileType.NPS,
    "benchmark": FileType.BENCHMARK,
    "ppf": FileType.PPF,
    "fd": FileType.FD,
    "bond": FileType.BOND,
    "bonds": FileType.BOND,
}


def detect_from_caption(caption: str) -> FileType | None:
    """Detect file type from user-provided caption."""
    if not caption:
        return None
    key = caption.strip().lower()
    return CAPTION_MAP.get(key)


def detect_file_type(file_path: str) -> FileType | None:
    path = Path(file_path)
    ext = path.suffix.lower()

    if ext == ".pdf":
        return FileType.CAS_PDF

    if ext == ".xlsx":
        try:
            import openpyxl
            wb = openpyxl.load_workbook(path, read_only=True)
            ws = wb.active
            headers = [str(c.value or "").lower() for c in next(ws.iter_rows(max_row=1))]
            wb.close()
            if any(h in headers for h in ("folio", "amc")):
                return FileType.CAS_XLSX
        except Exception:
            pass
        return FileType.CAS_XLSX  # default for xlsx

    if ext == ".csv":
        try:
            text = path.read_text(encoding="utf-8-sig", errors="replace")
            reader = csv.DictReader(text.strip().splitlines())
            cols = set(c.strip().lower() for c in (reader.fieldnames or []))
        except Exception:
            return None

        # Kite tradebook
        if {"trade_date", "symbol", "trade_type"}.issubset(cols):
            return FileType.KITE_TRADEBOOK

        # RSU
        if {"vestdate", "grossshares"}.issubset(cols) or {"vestdate", "netshares"}.issubset(cols):
            return FileType.RSU

        # ESPP
        if {"purchasedate", "purchaseprice_usd"}.issubset(cols) or {"purchasedate", "shares"}.issubset(cols):
            return FileType.ESPP

        # NPS (check before EPF — NPS has scheme or voluntarycontribution)
        if {"employeecontribution", "closingbalance"}.issubset(cols) and (
            "scheme" in cols or "voluntarycontribution" in cols
        ):
            return FileType.NPS

        # EPF
        if {"employeecontribution", "closingbalance"}.issubset(cols):
            return FileType.EPF

        # PPF
        if {"type", "balance"}.issubset(cols) and "amount" in cols:
            return FileType.PPF

        # FD
        if {"fd_id", "principal", "rate"}.issubset(cols):
            return FileType.FD

        # Bond
        if {"bond_id", "facevalue", "couponrate"}.issubset(cols):
            return FileType.BOND

        # Benchmark
        if "close" in cols or "tri" in cols:
            if "date" in cols:
                return FileType.BENCHMARK

    return None


def generate_filename(file_type: FileType, original_name: str) -> str:
    today = date.today().isoformat()

    naming = {
        FileType.CAS_XLSX: f"CAS_MFCentral_{today}.xlsx",
        FileType.CAS_PDF: f"CAS_{today}.pdf",
        FileType.KITE_TRADEBOOK: original_name,
        FileType.RSU: f"rsu_{today}.csv",
        FileType.ESPP: f"espp_{today}.csv",
        FileType.EPF: "epf.csv",
        FileType.NPS: "nps.csv",
    }
    return naming.get(file_type, original_name)
