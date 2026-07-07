"""
cas_parser.py
-------------
Parses CAMS/KFintech Consolidated Account Statement text into Transaction list.

Two public functions:
  - parse_cas_text()  — works on pre-extracted text; fully testable without pdfminer.
  - parse_cas()       — extracts text from a PDF using pdfplumber, then calls parse_cas_text().
                        Requires pdfminer.six to be installed. Raises ImportError if missing.

CAS transaction line format (CAMS):
  Date  Description  Amount  Units  NAV  UnitBalance
  Amount in parens = outflow (investment); plain = inflow (redemption/dividend)
  Units  in parens = units leaving; plain = units arriving
"""
import re
import hashlib
from datetime import date, datetime
from pathlib import Path
from typing import Optional

from src.models import Transaction, Security

# ---------------------------------------------------------------------------
# Regex: matches one CAS transaction line
# Groups: (date)(description)(amount)(units)(nav)(balance)
# ---------------------------------------------------------------------------
_TXN_RE = re.compile(
    r"^(\d{2}-\w{3}-\d{4})"       # date  e.g. 05-Apr-2023
    r"\s+(.+?)\s{2,}"              # description (greedy up to 2+ spaces)
    r"([\(\d,\.]+\)?)\s*"          # amount  e.g. (5,000.00) or 3,500.00
    r"([\(\d,\.]+\)?)\s*"          # units   e.g. 23.456 or (14.000)
    r"([\d,\.]+\*?)\s*"            # nav/price
    r"([\d,\.]+)"                  # unit balance
)

_SKIP_RE = re.compile(r"(Opening Balance|Closing Balance)", re.I)

_TXN_TYPE_MAP = {
    "purchase - sip": "SIP",
    "systematic investment": "SIP",
    "sip":            "SIP",
    "purchase":       "Buy",
    "switch in":      "SwitchIn",
    "switch out":     "SwitchOut",
    "redemption":     "Sell",
    "dividend":       "Dividend",
    "reinvestment":   "Dividend",
}


def _parse_amount(s: str) -> float:
    """'(5,000.00)' → -5000.0   '3,500.00' → 3500.0"""
    s = s.strip()
    negative = s.startswith("(")
    cleaned = re.sub(r"[(),\s]", "", s)
    val = float(cleaned) if cleaned else 0.0
    return -val if negative else val


def _parse_date(s: str) -> date:
    return datetime.strptime(s.strip(), "%d-%b-%Y").date()


def _make_txn_id(account_id: str, txn_date: date, security_id: str, amount: float, unit_balance: float) -> str:
    raw = f"{account_id}|{txn_date}|{security_id}|{amount:.4f}|{unit_balance:.3f}"
    return "T" + hashlib.md5(raw.encode()).hexdigest()[:12].upper()


def _infer_txn_type(description: str) -> str:
    desc = description.lower().strip()
    for key, val in _TXN_TYPE_MAP.items():
        if key in desc:
            return val
    return "Buy"


def _detect_security_by_isin(isin: str, securities: dict[str, Security]) -> Optional[str]:
    for sec_id, sec in securities.items():
        if sec.isin and sec.isin == isin:
            return sec_id
    return None


def _detect_security_by_name(scheme_name: str, securities: dict[str, Security]) -> Optional[str]:
    scheme_lower = " ".join(scheme_name.lower().split())
    for sec_id, sec in securities.items():
        sec_lower = " ".join(sec.name.lower().split())
        if sec_lower in scheme_lower or scheme_lower in sec_lower:
            return sec_id
    return None


def parse_cas_text(
    text: str,
    account_id: str,
    securities: dict[str, Security],
    source_file: str,
) -> list[Transaction]:
    """
    Parse CAS text (already extracted from PDF or synthetic) into Transactions.
    Skips transactions for schemes not found in the securities dict.
    """
    transactions: list[Transaction] = []
    current_security_id: Optional[str] = None

    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue

        # Detect ISIN anywhere in the line (inline in scheme description, or on its own line).
        # MFCentral CAS embeds ISIN in the scheme header line: "Fund Name ... ISIN: INF123X01234"
        _isin_m = re.search(r'\bISIN\s*:\s*([A-Z]{2}[A-Z0-9]{10})\b', line, re.IGNORECASE)
        if _isin_m:
            current_security_id = _detect_security_by_isin(_isin_m.group(1), securities)
            continue

        # Standalone ISIN line — happens when long scheme name wraps and ISIN lands alone.
        if re.fullmatch(r'[A-Z]{2}[A-Z0-9]{10}', line):
            current_security_id = _detect_security_by_isin(line, securities)
            continue

        if line.lower().startswith("scheme") and ":" in line:
            scheme_name = line.split(":", 1)[1].strip()
            if current_security_id is None:
                current_security_id = _detect_security_by_name(scheme_name, securities)
            continue

        # Reset on new folio block (starts a new scheme section)
        if line.lower().startswith("folio no"):
            current_security_id = None
            continue

        if current_security_id is None:
            continue

        if _SKIP_RE.search(line):
            continue

        m = _TXN_RE.match(line)
        if not m:
            continue

        txn_date     = _parse_date(m.group(1))
        description  = m.group(2).strip()
        amount_raw   = _parse_amount(m.group(3))
        units_raw    = _parse_amount(m.group(4))
        nav          = float(re.sub(r"[,\*\s]", "", m.group(5)))
        unit_balance = float(re.sub(r"[,\s]", "", m.group(6)))

        txn_type = _infer_txn_type(description)

        # Skip cancelled / zero-unit entries
        if abs(units_raw) < 1e-9:
            continue

        # Normalise sign convention
        if txn_type in ("Sell", "SwitchOut"):
            net_amount = abs(amount_raw)     # cash inflow → positive
            units      = -abs(units_raw)     # units leave  → negative
        else:
            net_amount = -abs(amount_raw)    # cash outflow → negative
            units      = abs(units_raw)      # units arrive → positive

        txn_id = _make_txn_id(account_id, txn_date, current_security_id, net_amount, unit_balance)

        transactions.append(Transaction(
            txn_id=txn_id,
            txn_date=txn_date,
            account_id=account_id,
            security_id=current_security_id,
            txn_type=txn_type,
            units=units,
            price_per_unit=nav,
            gross_amount=net_amount,
            fees=0.0,
            taxes=0.0,
            net_amount=net_amount,
            currency="INR",
            fx_rate_inr=1.0,
            net_amount_inr=net_amount,
            source_file=source_file,
        ))

    # Deduplicate: MFCentral repeats the last row of each page at the top of the next page.
    seen_ids: set = set()
    deduped = []
    for t in transactions:
        if t.txn_id not in seen_ids:
            seen_ids.add(t.txn_id)
            deduped.append(t)
    return deduped


def parse_cas(
    pdf_path: Path,
    account_id: str,
    securities: dict[str, Security],
) -> list[Transaction]:
    """
    Extract text from a CAS PDF and parse into Transactions.
    Requires pdfplumber + pdfminer.six. Install with:
      sudo apt install python3-pdfminer   (or pip install pdfminer.six)
    """
    try:
        import pdfplumber
    except ImportError:
        raise ImportError(
            "pdfplumber / pdfminer.six is not installed. "
            "Install with: sudo apt install python3-pdfminer\n"
            f"PDF not parsed: {pdf_path}"
        )

    text_parts = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            text_parts.append(page.extract_text() or "")
    full_text = "\n".join(text_parts)
    return parse_cas_text(full_text, account_id, securities, str(pdf_path.name))
