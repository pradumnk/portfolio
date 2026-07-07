from datetime import date
from src.parsers.bond_parser import parse_bond_csv_text


BOND_CSV = """\
Bond_ID,Name,FaceValue,CouponRate,CouponFrequency,PurchaseDate,MaturityDate,PurchasePrice
BOND001,REC_54EC,5000000,5.00,Annual,2024-12-15,2029-12-15,5000000
"""


def test_parse_bond_csv_text_count():
    bonds = parse_bond_csv_text(BOND_CSV)
    assert len(bonds) == 1


def test_parse_bond_csv_text_first():
    bonds = parse_bond_csv_text(BOND_CSV)
    b = bonds[0]
    assert b.bond_id == "BOND001"
    assert b.name == "REC_54EC"
    assert b.face_value == 5000000.0
    assert b.coupon_rate == 5.0
    assert b.coupon_frequency == "Annual"
    assert b.purchase_date == date(2024, 12, 15)
    assert b.maturity_date == date(2029, 12, 15)
    assert b.purchase_price == 5000000.0


def test_parse_bond_csv_text_empty():
    bonds = parse_bond_csv_text(
        "Bond_ID,Name,FaceValue,CouponRate,CouponFrequency,PurchaseDate,MaturityDate,PurchasePrice\n"
    )
    assert bonds == []
