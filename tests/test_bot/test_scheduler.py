from unittest.mock import MagicMock, patch
from bot.scheduler import register_jobs


def test_jobs_registered():
    """Verify monthly digest and FY-end tax jobs are registered."""
    app = MagicMock()
    jq = MagicMock()
    app.job_queue = jq
    with patch("bot.scheduler.load_bot_config", return_value={
        "chat_ids": {12345},
        "cache_path": "/tmp/test_cache.json",
        "history_path": "/tmp/test_history.csv",
        "settings": {},
    }):
        register_jobs(app)
    # monthly_digest (run_monthly) + tax reminder (run_custom with cron day="15,25")
    assert jq.run_monthly.call_count == 1
    assert jq.run_custom.call_count == 1


def test_no_jobs_when_no_chat_ids():
    app = MagicMock()
    jq = MagicMock()
    app.job_queue = jq
    with patch("bot.scheduler.load_bot_config", return_value={
        "chat_ids": set(), "settings": {},
    }):
        register_jobs(app)
    assert jq.run_monthly.call_count == 0
