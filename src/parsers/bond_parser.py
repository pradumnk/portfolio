"""Parse user-maintained Bond CSV into Bond objects.

Bond CSV format:
  Bond_ID,Name,FaceValue,CouponRate,CouponFrequency,PurchaseDate,MaturityDate,PurchasePrice

Public API:
  parse_bond_csv_text(text) -> list[Bond]
  parse_bond_csv(path) -> list[Bond]
"""
import csv
import io
from datetime import datetime
from pathlib import Path

from src.models import Bond


def _parse_date(s: str):
    return datetime.strptime(s.strip(), "%Y-%m-%d").date()


def parse_bond_csv_text(text: str) -> list:
    reader = csv.DictReader(io.StringIO(text.strip()))
    bonds = []
    for row in reader:
        bonds.append(Bond(
            bond_id=row["Bond_ID"].strip(),
            name=row["Name"].strip(),
            face_value=float(row["FaceValue"].strip()),
            coupon_rate=float(row["CouponRate"].strip()),
            coupon_frequency=row["CouponFrequency"].strip(),
            purchase_date=_parse_date(row["PurchaseDate"]),
            maturity_date=_parse_date(row["MaturityDate"]),
            purchase_price=float(row["PurchasePrice"].strip()),
        ))
    return bonds


def parse_bond_csv(path: Path) -> list:
    return parse_bond_csv_text(path.read_text(encoding="utf-8-sig"))
