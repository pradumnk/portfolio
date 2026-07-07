"""Tests for NSE/BSE stock price fetching via Yahoo Finance — uses mocked HTTP responses."""
from datetime import date
from unittest.mock import patch, MagicMock
from src.engine.prices import fetch_nse_stock_price


def _mock_yahoo_response(price: float, status_code: int = 200):
    mock_resp = MagicMock()
    mock_resp.status_code = status_code
    mock_resp.raise_for_status = MagicMock()
    mock_resp.json.return_value = {
        "chart": {"result": [{"meta": {"regularMarketPrice": price}}]}
    }
    return mock_resp


@patch("src.engine.prices.requests.get")
def test_fetch_nse_stock_price(mock_get):
    mock_get.return_value = _mock_yahoo_response(2500.50)
    price = fetch_nse_stock_price("RELIANCE", "RELIANCE", date(2026, 7, 1))
    assert price.security_id == "RELIANCE"
    assert price.price_inr == 2500.50
    assert price.currency == "INR"
    assert price.source == "yahoo"


@patch("src.engine.prices.requests.get")
def test_fetch_nse_fallback_to_bse(mock_get):
    """If .NS returns 404, falls back to .BO."""
    mock_get.side_effect = [
        _mock_yahoo_response(0, status_code=404),
        _mock_yahoo_response(0.54),
    ]
    price = fetch_nse_stock_price("VIVIDHA", "VIVIDHA", date(2026, 7, 1))
    assert price.security_id == "VIVIDHA"
    assert price.price_inr == 0.54


@patch("src.engine.prices.requests.get")
def test_fetch_nse_stock_price_network_error(mock_get):
    mock_get.side_effect = Exception("timeout")
    try:
        fetch_nse_stock_price("TCS", "TCS", date(2026, 7, 1))
        assert False, "Should have raised"
    except Exception as e:
        assert "timeout" in str(e)
