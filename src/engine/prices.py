"""
prices.py
---------
Prices engine — fetches NAVs and stock prices.

Returns Price dataclass objects instead of raw dicts.
Adds manual_price() for USD-denominated employer stock.

NAV fetching flow:
  1. Check in-memory cache (_nav_cache)
  2. Check file cache (.nav_cache.json)
  3. Search mfapi.in for scheme code by name
  4. Fetch latest NAV; write to both caches

Public API:
  fetch_nav(security)                                    -> Price
  fetch_stock_price(security_id, ticker, as_of)          -> Price
  manual_price(security_id, price_usd, fx_inr, as_of)   -> Price
  clear_nav_cache()
"""
import json
import requests
from datetime import date, datetime
from pathlib import Path

from src.models import Security, Price

MFAPI_SEARCH = "https://api.mfapi.in/mf/search"
MFAPI_NAV    = "https://api.mfapi.in/mf/{code}"
CACHE_FILE   = Path(__file__).parent.parent.parent / ".nav_cache.json"
YAHOO_CHART  = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
_YF_HEADERS  = {"User-Agent": "Mozilla/5.0"}

# Map scheme name → scheme code for funds that auto-search gets wrong
MANUAL_OVERRIDES: dict = {}

# In-memory session cache: name → {scheme_code, nav, nav_date, matched_name}
_nav_cache: dict = {}


def _load_file_cache() -> dict:
    if CACHE_FILE.exists():
        try:
            return json.loads(CACHE_FILE.read_text())
        except Exception:
            pass
    return {}


def _save_file_cache(cache: dict):
    try:
        CACHE_FILE.write_text(json.dumps(cache, indent=2))
    except Exception:
        pass


def _search_scheme_code(scheme_name: str):
    """Search mfapi.in for a scheme. Returns (code, matched_name) or (None, '')."""
    words = scheme_name.split()
    for length in [len(words), max(3, len(words) - 1), 3, 2]:
        query = " ".join(words[:length])
        try:
            resp = requests.get(MFAPI_SEARCH, params={"q": query}, timeout=10)
            resp.raise_for_status()
            results = resp.json()
            if results:
                best = results[0]
                for r in results:
                    rn = r["schemeName"].lower()
                    sn = scheme_name.lower()
                    if "direct" in rn and "direct" in sn and "growth" in rn and "growth" in sn:
                        best = r
                        break
                return int(best["schemeCode"]), best["schemeName"]
        except Exception:
            continue
    return None, ""


def fetch_nav(security: Security) -> Price:
    """
    Fetch the latest NAV for a mutual fund Security.

    Uses in-memory cache then file cache to avoid repeated API calls.
    Raises RuntimeError if scheme cannot be found.
    """
    global _nav_cache
    name = security.name

    # 1. In-memory cache
    cached = _nav_cache.get(name)

    # 2. File cache
    if cached is None:
        file_cache = _load_file_cache()
        cached = file_cache.get(name)
        if cached:
            _nav_cache[name] = cached

    if cached:
        nav_date = datetime.strptime(cached["nav_date"], "%d-%m-%Y").date()
        return Price(
            price_date=nav_date,
            security_id=security.id,
            price=cached["nav"],
            currency="INR",
            fx_rate_inr=1.0,
            price_inr=cached["nav"],
            source="cache",
        )

    # 3. Resolve scheme code
    code = MANUAL_OVERRIDES.get(name)
    matched_name = name
    if code is None:
        code, matched_name = _search_scheme_code(name)
    if code is None:
        raise RuntimeError(f"Could not find scheme code for: {name!r}")

    # 4. Fetch NAV
    resp = requests.get(MFAPI_NAV.format(code=code), timeout=10)
    resp.raise_for_status()
    api_data = resp.json()
    latest      = api_data["data"][0]
    nav_val     = float(latest["nav"])
    nav_date_str= latest["date"]
    nav_date    = datetime.strptime(nav_date_str, "%d-%m-%Y").date()

    entry = {
        "scheme_code":  code,
        "matched_name": matched_name,
        "nav":          nav_val,
        "nav_date":     nav_date_str,
    }
    _nav_cache[name] = entry
    file_cache = _load_file_cache()
    file_cache[name] = entry
    _save_file_cache(file_cache)

    return Price(
        price_date=nav_date,
        security_id=security.id,
        price=nav_val,
        currency="INR",
        fx_rate_inr=1.0,
        price_inr=nav_val,
        source="api",
    )


def fetch_stock_price(security_id: str, ticker: str, as_of: date) -> Price:
    """
    Fetch current stock price and USD/INR rate from Yahoo Finance.

    Args:
        security_id: e.g. "EMPLOYER_STOCK"
        ticker:      Yahoo Finance symbol, e.g. "AAPL"
        as_of:       Date to record on the returned Price object.

    Returns:
        Price with source="yahoo".
    Raises:
        requests.RequestException or RuntimeError on network/parse failure.
    """
    stock_resp = requests.get(
        YAHOO_CHART.format(symbol=ticker),
        headers=_YF_HEADERS, timeout=10,
    )
    stock_resp.raise_for_status()
    stock_meta = stock_resp.json()["chart"]["result"][0]["meta"]
    price_usd  = float(stock_meta["regularMarketPrice"])

    fx_resp = requests.get(
        YAHOO_CHART.format(symbol="USDINR=X"),
        headers=_YF_HEADERS, timeout=10,
    )
    fx_resp.raise_for_status()
    fx_meta  = fx_resp.json()["chart"]["result"][0]["meta"]
    fx_rate  = float(fx_meta["regularMarketPrice"])

    return Price(
        price_date=as_of,
        security_id=security_id,
        price=price_usd,
        currency="USD",
        fx_rate_inr=fx_rate,
        price_inr=round(price_usd * fx_rate, 4),
        source="yahoo",
    )


def manual_price(security_id: str, price_usd: float, fx_inr: float, as_of: date) -> Price:
    """Create a Price for a USD-denominated security using a manual FX rate."""
    return Price(
        price_date=as_of,
        security_id=security_id,
        price=price_usd,
        currency="USD",
        fx_rate_inr=fx_inr,
        price_inr=round(price_usd * fx_inr, 4),
        source="manual",
    )


def clear_nav_cache():
    """Clear both in-memory and file cache (use with --refresh-nav flag)."""
    global _nav_cache
    _nav_cache = {}
    if CACHE_FILE.exists():
        CACHE_FILE.unlink()


# ── Indian stock prices via Yahoo Finance (.NS suffix) ───────────────────

def fetch_nse_stock_price(security_id: str, symbol: str, as_of: date) -> Price:
    """Fetch Indian stock price from Yahoo Finance using .NS suffix, falling back to .BO.

    Args:
        security_id: Security ID in portfolio (e.g., "RELIANCE")
        symbol: NSE/BSE symbol (e.g., "RELIANCE")
        as_of: Date to record on the returned Price object

    Returns:
        Price with source="yahoo" in INR
    """
    for suffix in (".NS", ".BO"):
        yahoo_symbol = f"{symbol}{suffix}"
        resp = requests.get(
            YAHOO_CHART.format(symbol=yahoo_symbol),
            headers=_YF_HEADERS, timeout=10,
        )
        if resp.status_code == 200:
            meta = resp.json()["chart"]["result"][0]["meta"]
            price_inr = float(meta["regularMarketPrice"])
            return Price(
                price_date=as_of,
                security_id=security_id,
                price=price_inr,
                currency="INR",
                fx_rate_inr=1.0,
                price_inr=price_inr,
                source="yahoo",
            )
    # Both failed
    resp.raise_for_status()
