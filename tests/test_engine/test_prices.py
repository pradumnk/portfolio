from datetime import date
from unittest.mock import patch, MagicMock
from src.models import Security, Price
from src.engine.prices import fetch_nav, fetch_stock_price, manual_price


def _make_security():
    return Security(
        id="TATA_SMALL_CAP_G",
        name="Tata Small Cap Fund Direct Growth",
        type="MutualFund",
        asset_class="IndiaEquity",
        sub_asset_class="SmallCap",
        geography="IN",
        employer_stock=False,
        liquidity="Liquid",
        isin="INF277K01ZM5",
    )


@patch("src.engine.prices.requests.get")
def test_fetch_nav_returns_price_object(mock_get):
    mock_resp = MagicMock()
    mock_resp.json.side_effect = [
        [{"schemeCode": 119551, "schemeName": "Tata Small Cap Fund Direct Growth"}],
        {"meta": {"scheme_name": "Tata Small Cap Fund Direct Growth"},
         "data": [{"date": "18-06-2026", "nav": "42.1500"}]},
    ]
    mock_resp.raise_for_status = MagicMock()
    mock_get.return_value = mock_resp

    from src.engine import prices as prices_module
    prices_module._nav_cache = {}   # clear in-memory cache

    sec = _make_security()
    price = fetch_nav(sec)
    assert isinstance(price, Price)
    assert price.security_id == "TATA_SMALL_CAP_G"
    assert price.price == 42.15
    assert price.currency == "INR"
    assert price.fx_rate_inr == 1.0
    assert price.price_inr == 42.15


@patch("src.engine.prices.requests.get")
def test_fetch_nav_uses_cache_on_second_call(mock_get):
    mock_resp = MagicMock()
    mock_resp.json.side_effect = [
        [{"schemeCode": 119551, "schemeName": "Tata Small Cap Fund Direct Growth"}],
        {"meta": {}, "data": [{"date": "18-06-2026", "nav": "42.1500"}]},
    ]
    mock_resp.raise_for_status = MagicMock()
    mock_get.return_value = mock_resp

    from src.engine import prices as prices_module
    # Clear both in-memory and file cache so test is fully isolated
    prices_module._nav_cache = {}
    if prices_module.CACHE_FILE.exists():
        prices_module.CACHE_FILE.unlink()

    sec = _make_security()
    fetch_nav(sec)
    fetch_nav(sec)
    # API should only be called twice (search + fetch) for the first call;
    # second fetch_nav() should hit in-memory cache with 0 extra calls
    assert mock_get.call_count == 2


@patch("src.engine.prices.requests.get")
def test_fetch_stock_price_returns_price_object(mock_get):
    def _yf_resp(symbol):
        m = MagicMock()
        m.raise_for_status = MagicMock()
        if "USDINR" in symbol:
            m.json.return_value = {"chart": {"result": [{"meta": {"regularMarketPrice": 84.5}}]}}
        else:
            m.json.return_value = {"chart": {"result": [{"meta": {"regularMarketPrice": 215.0}}]}}
        return m

    mock_get.side_effect = lambda url, **kw: _yf_resp(url)

    price = fetch_stock_price("EMPLOYER_STOCK", "ACME", date(2026, 6, 21))
    assert isinstance(price, Price)
    assert price.security_id == "EMPLOYER_STOCK"
    assert price.currency == "USD"
    assert price.price == 215.0
    assert price.fx_rate_inr == 84.5
    assert abs(price.price_inr - 215.0 * 84.5) < 0.01
    assert price.source == "yahoo"


def test_manual_price_usd_converted():
    price = manual_price("EMPLOYER_STOCK", price_usd=47.50, fx_inr=84.20, as_of=date(2026, 6, 18))
    assert isinstance(price, Price)
    assert price.security_id == "EMPLOYER_STOCK"
    assert price.currency == "USD"
    assert price.fx_rate_inr == 84.20
    assert abs(price.price_inr - 47.50 * 84.20) < 0.01
    assert price.source == "manual"


def test_manual_price_date_recorded():
    price = manual_price("EMPLOYER_STOCK", price_usd=100.0, fx_inr=83.0, as_of=date(2024, 6, 1))
    assert price.price_date == date(2024, 6, 1)
