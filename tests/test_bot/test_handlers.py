"""Handler tests — mock Telegram API, test auth + command logic."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from bot.handlers import _authorized, _compute_alerts
from bot.cache import PortfolioCache


def _mock_update(chat_id):
    update = MagicMock()
    update.effective_chat.id = chat_id
    update.message = AsyncMock()
    update.message.reply_text = AsyncMock()
    return update


def test_authorized_accepts_valid_chat_id():
    with patch("bot.handlers._config", {"chat_ids": {12345}}):
        update = _mock_update(12345)
        assert _authorized(update) is True


def test_authorized_rejects_unknown_chat_id():
    with patch("bot.handlers._config", {"chat_ids": {12345}}):
        update = _mock_update(99999)
        assert _authorized(update) is False


def test_compute_alerts_employer_concentration():
    cache = PortfolioCache(
        allocation=[
            {"asset_class": "EmployerStock", "current_weight": 0.49,
             "target_weight": 0.20, "drift": 0.29, "rebalance_flag": True},
            {"asset_class": "IndiaEquity", "current_weight": 0.51,
             "target_weight": 0.40, "drift": 0.11, "rebalance_flag": True},
        ]
    )
    settings = {"concentration_alerts": {"single_fund_max": 0.20}, "tax_rules": {}}
    alerts = _compute_alerts(cache, settings)
    assert any("EmployerStock" in a for a in alerts)


def test_compute_alerts_rebalance_needed():
    cache = PortfolioCache(
        allocation=[
            {"asset_class": "Debt", "current_weight": 0.05,
             "target_weight": 0.10, "drift": -0.05, "rebalance_flag": False},
            {"asset_class": "IndiaEquity", "current_weight": 0.60,
             "target_weight": 0.40, "drift": 0.20, "rebalance_flag": True},
        ]
    )
    alerts = _compute_alerts(cache, {"concentration_alerts": {}, "tax_rules": {}})
    assert any("IndiaEquity" in a for a in alerts)
