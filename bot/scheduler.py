"""Scheduled jobs — monthly digest (Feature H), FY-end tax reminder (Feature F)."""
import logging
from datetime import time

from bot.config import load_bot_config

logger = logging.getLogger(__name__)


def register_jobs(application):
    config = load_bot_config()
    chat_ids = config.get("chat_ids", set())
    if not chat_ids:
        return

    jq = application.job_queue
    if jq is None:
        logger.warning("JobQueue not available — scheduled jobs disabled. "
                       "Install: pip install 'python-telegram-bot[job-queue]'")
        return
    chat_id = next(iter(chat_ids))
    job_data = {"chat_id": chat_id, "config": config}

    # Feature H — monthly digest, 1st of each month at 09:00
    jq.run_monthly(
        _monthly_digest_job,
        when=time(hour=9, minute=0),
        day=1,
        data=job_data,
        name="monthly_digest",
    )

    # Feature F — FY-end tax reminder, 15-Mar and 25-Mar at 09:00
    jq.run_custom(
        _tax_reminder_job,
        data=job_data,
        job_kwargs={"trigger": "cron", "month": 3, "day": "15,25",
                    "hour": 9, "minute": 0},
        name="tax_reminder",
    )


async def _monthly_digest_job(context):
    data = context.job.data
    chat_id = data["chat_id"]
    config = data["config"]
    try:
        from scripts.refresh import run_refresh
        run_refresh()

        from bot.cache import load_cache
        from src.engine.history import read_history
        from bot.formatters import format_monthly_digest

        cache = load_cache(config["cache_path"])
        history = read_history(config["history_path"])
        msg = format_monthly_digest(cache, history)
        await context.bot.send_message(chat_id=chat_id, text=msg)
    except Exception as e:
        logger.exception("Monthly digest failed")
        await context.bot.send_message(
            chat_id=chat_id,
            text=f"Monthly digest skipped — refresh failed ({e}). Run /refresh manually later.",
        )


async def _tax_reminder_job(context):
    data = context.job.data
    chat_id = data["chat_id"]
    config = data["config"]
    try:
        from scripts.refresh import run_refresh
        run_refresh()

        from bot.cache import load_cache
        from bot.formatters import format_tax_harvest_reminder

        cache = load_cache(config["cache_path"])
        msg = format_tax_harvest_reminder(cache)
        await context.bot.send_message(chat_id=chat_id, text=msg)
    except Exception as e:
        logger.exception("Tax reminder failed")
        await context.bot.send_message(
            chat_id=chat_id,
            text=f"FY-end tax reminder skipped — refresh failed ({e}). Run /refresh manually later.",
        )
