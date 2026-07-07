#!/usr/bin/env python3
"""
scripts/validate.py — Quick integrity check without rebuilding the workbook.

Usage:
  python scripts/validate.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.config_loader import load_accounts, load_securities
from src.validator import validate

accounts   = load_accounts()
securities = load_securities()
print(f"Accounts  : {len(accounts)}")
print(f"Securities: {len(securities)}")

warnings = validate([], [], [], [], securities, accounts)
if warnings:
    print(f"\n{len(warnings)} warning(s):")
    for w in warnings:
        print(f"  [WARN] {w}")
else:
    print("\n[OK] Config check clean — no warnings.")
