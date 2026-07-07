import math
from datetime import date
from pathlib import Path
from src.models import Holding, AllocationRow, RetirementSnapshot
from bot.cache import PortfolioCache, save_cache, load_cache, build_cache, CACHE_VERSION
from src.workbook.builder import PortfolioData


def test_save_and_load_roundtrip(tmp_path):
    path = tmp_path / "cache.json"
    cache = PortfolioCache(as_of_date="2026-06-27", net_worth=1234567, investable=900000,
                           retirement=334567, xirr_india=0.142, xirr_us=0.315)
    save_cache(cache, path)
    loaded = load_cache(path)
    assert loaded is not None
    assert loaded.net_worth == 1234567
    assert loaded.xirr_india == 0.142


def test_nan_saved_as_null_and_restored(tmp_path):
    path = tmp_path / "cache.json"
    cache = PortfolioCache(xirr_india=float("nan"))
    save_cache(cache, path)
    loaded = load_cache(path)
    assert math.isnan(loaded.xirr_india)


def test_version_mismatch_returns_none(tmp_path):
    path = tmp_path / "cache.json"
    cache = PortfolioCache()
    save_cache(cache, path)
    # Tamper with version
    import json
    data = json.loads(path.read_text())
    data["cache_version"] = 999
    path.write_text(json.dumps(data))
    assert load_cache(path) is None


def test_missing_file_returns_none(tmp_path):
    assert load_cache(tmp_path / "nope.json") is None


def test_build_cache_from_portfolio_data():
    data = PortfolioData(
        accounts={}, securities={}, transactions=[], lots=[], prices=[],
        holdings=[
            Holding("ACC1", "FA", 100, 10, 15, 1500, 1000, 500,
                    "IndiaEquity", False, "Liquid"),
        ],
        allocation=[
            AllocationRow("IndiaEquity", 1500, 1.0, 0.4, 0.6, True),
        ],
        retirement_snapshots=[
            RetirementSnapshot(date(2026, 5, 1), "EPF_MAIN", 0, 0, 0, 50000),
        ],
        tax_lots=[], warnings=[], xirr_india=0.12, xirr_us=0.3,
        as_of_date=date(2026, 6, 27), settings={"target_allocation": {}},
    )
    cache = build_cache(data)
    assert cache.net_worth == 51500  # 1500 liquid + 50000 retirement
    assert cache.investable == 1500
    assert cache.as_of_date == "2026-06-27"
