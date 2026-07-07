from datetime import date
from src.parsers.fd_parser import parse_fd_csv_text, compute_fd_current_value
from src.models import FixedDeposit


FD_CSV = """\
FD_ID,Bank,OpenDate,MaturityDate,Principal,Rate,Compounding
FD001,SBI,2025-01-15,2026-01-15,500000,7.10,Quarterly
FD002,HDFC,2024-06-01,2027-06-01,300000,7.25,Quarterly
"""


def test_parse_fd_csv_text_count():
    fds = parse_fd_csv_text(FD_CSV)
    assert len(fds) == 2


def test_parse_fd_csv_text_first():
    fds = parse_fd_csv_text(FD_CSV)
    fd = fds[0]
    assert fd.fd_id == "FD001"
    assert fd.bank == "SBI"
    assert fd.principal == 500000.0
    assert fd.rate == 7.10
    assert fd.compounding == "Quarterly"
    assert fd.open_date == date(2025, 1, 15)
    assert fd.maturity_date == date(2026, 1, 15)


def test_parse_fd_csv_text_empty():
    fds = parse_fd_csv_text("FD_ID,Bank,OpenDate,MaturityDate,Principal,Rate,Compounding\n")
    assert fds == []


def test_compute_fd_current_value_quarterly():
    fd = FixedDeposit("FD001", "SBI", date(2025, 1, 15), date(2026, 1, 15),
                      500000.0, 7.10, "Quarterly")
    value = compute_fd_current_value(fd, date(2026, 1, 15))
    # Approximate: P * (1 + r/n)^(n*t) with fractional day counting
    assert 536000 < value < 537000
    assert value > fd.principal


def test_compute_fd_current_value_half_year():
    fd = FixedDeposit("FD001", "SBI", date(2025, 1, 15), date(2026, 1, 15),
                      500000.0, 7.10, "Quarterly")
    value = compute_fd_current_value(fd, date(2025, 7, 15))
    # ~6 months of 7.1% quarterly compounding
    assert 517000 < value < 518500
    assert value > fd.principal


def test_compute_fd_current_value_matured():
    fd = FixedDeposit("FD001", "SBI", date(2025, 1, 15), date(2026, 1, 15),
                      500000.0, 7.10, "Quarterly")
    # Past maturity: cap at maturity value (same as at maturity)
    value = compute_fd_current_value(fd, date(2027, 1, 15))
    at_maturity = compute_fd_current_value(fd, date(2026, 1, 15))
    assert abs(value - at_maturity) < 0.01
