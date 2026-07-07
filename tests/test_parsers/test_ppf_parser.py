from datetime import date
from src.parsers.ppf_parser import parse_ppf_csv_text


PPF_CSV = """\
Date,Type,Amount,Balance
2020-04-15,Deposit,150000,150000
2021-03-31,Interest,10650,160650
2021-04-20,Deposit,150000,310650
"""


def test_parse_ppf_csv_text_row_count():
    rows = parse_ppf_csv_text(PPF_CSV)
    assert len(rows) == 3


def test_parse_ppf_csv_text_first_row():
    rows = parse_ppf_csv_text(PPF_CSV)
    r = rows[0]
    assert r.account_id == "PPF_MAIN"
    assert r.month == date(2020, 4, 15)
    assert r.employee_contribution == 150000.0
    assert r.employer_contribution == 0.0
    assert r.closing_balance == 150000.0


def test_parse_ppf_csv_text_interest_row():
    rows = parse_ppf_csv_text(PPF_CSV)
    r = rows[1]
    assert r.interest_or_returns == 10650.0
    assert r.employee_contribution == 0.0
    assert r.closing_balance == 160650.0


def test_parse_ppf_csv_text_empty():
    rows = parse_ppf_csv_text("Date,Type,Amount,Balance\n")
    assert rows == []
