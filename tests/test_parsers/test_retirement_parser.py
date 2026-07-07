from datetime import date
from src.parsers.retirement_parser import parse_epf_csv_text, parse_nps_csv_text

SAMPLE_EPF = """Month,EmployeeContribution,EmployerContribution,Interest,ClosingBalance,Notes
2024-04-01,1800,1800,0,180000,
2024-05-01,1800,1800,0,183600,
2024-03-31,0,0,13104,196704,Annual interest credit
"""

SAMPLE_NPS = """Month,EmployeeContribution,EmployerContribution,VoluntaryContribution,ClosingBalance,Scheme,Notes
2024-04-01,2000,2000,0,50000,NPS_EQ,
2024-05-01,2000,2000,0,54200,NPS_EQ,
"""


def test_epf_rows_parsed():
    rows = parse_epf_csv_text(SAMPLE_EPF)
    assert len(rows) == 3
    assert rows[0].month == date(2024, 4, 1)
    assert rows[0].employee_contribution == 1800
    assert rows[2].interest_or_returns == 13104


def test_epf_account_id():
    rows = parse_epf_csv_text(SAMPLE_EPF)
    assert all(r.account_id == "EPF_MAIN" for r in rows)


def test_epf_closing_balance():
    rows = parse_epf_csv_text(SAMPLE_EPF)
    assert rows[1].closing_balance == 183600


def test_epf_notes():
    rows = parse_epf_csv_text(SAMPLE_EPF)
    assert rows[2].notes == "Annual interest credit"
    assert rows[0].notes is None


def test_epf_employer_contribution():
    rows = parse_epf_csv_text(SAMPLE_EPF)
    assert rows[0].employer_contribution == 1800


def test_nps_rows_parsed():
    rows = parse_nps_csv_text(SAMPLE_NPS)
    assert len(rows) == 2
    assert rows[0].account_id == "NPS_TIER1"
    assert rows[1].closing_balance == 54200


def test_nps_month_parsed():
    rows = parse_nps_csv_text(SAMPLE_NPS)
    assert rows[0].month == date(2024, 4, 1)


def test_nps_contributions():
    rows = parse_nps_csv_text(SAMPLE_NPS)
    assert rows[0].employee_contribution == 2000
    assert rows[0].employer_contribution == 2000


def test_epf_empty_returns_empty():
    rows = parse_epf_csv_text("Month,EmployeeContribution,EmployerContribution,Interest,ClosingBalance,Notes\n")
    assert rows == []


def test_nps_empty_returns_empty():
    rows = parse_nps_csv_text(
        "Month,EmployeeContribution,EmployerContribution,VoluntaryContribution,ClosingBalance,Scheme,Notes\n"
    )
    assert rows == []


# ── v3: NPS with NAV/Units columns ────────────────────────────────────
NPS_V3_CSV = """\
Month,EmployeeContribution,EmployerContribution,VoluntaryContribution,ClosingBalance,Scheme,Notes,NAV,Units,CumulativeUnits
2026-06-01,5000,0,0,350000,NPS_EQ_01,auto,50.0000,200.0000,7000.0000
2026-07-01,5000,0,0,365000,NPS_EQ_01,auto,51.0000,196.0000,7196.0000
"""

NPS_LEGACY_CSV = """\
Month,EmployeeContribution,EmployerContribution,VoluntaryContribution,ClosingBalance,Scheme,Notes
2026-05-01,5000,0,0,335000,NPS_EQ_01,
"""


def test_nps_v3_columns_present():
    rows = parse_nps_csv_text(NPS_V3_CSV)
    assert len(rows) == 2
    r = rows[0]
    assert r.closing_balance == 350000.0
    assert r.notes == "auto"


def test_nps_legacy_backward_compat():
    rows = parse_nps_csv_text(NPS_LEGACY_CSV)
    assert len(rows) == 1
    r = rows[0]
    assert r.closing_balance == 335000.0
