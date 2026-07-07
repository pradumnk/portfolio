"""Telegram command handlers."""
import fcntl
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from bot.config import load_bot_config
from bot.cache import load_cache, save_cache, build_cache
from bot.formatters import (
    format_networth, format_xirr, format_allocation,
    format_tax, format_refresh_summary,
)

logger = logging.getLogger(__name__)
_config = load_bot_config()
_cache = load_cache(_config["cache_path"])


def _authorized(update) -> bool:
    return update.effective_chat.id in _config["chat_ids"]


def _compute_alerts(cache, settings) -> list[str]:
    """Compute data-driven alerts from cache + settings."""
    alerts = []
    for a in cache.allocation:
        if a.get("asset_class") == "EmployerStock" and a.get("drift", 0) > 0.05:
            alerts.append(
                f"Concentration — EmployerStock at {a['current_weight']*100:.0f}% "
                f"(target {a['target_weight']*100:.0f}%)"
            )
        elif a.get("rebalance_flag") and a.get("asset_class") != "EmployerStock":
            sign = "+" if a.get("drift", 0) > 0 else ""
            alerts.append(f"Rebalance — {a['asset_class']} drift {sign}{a['drift']*100:.1f}%")
    # LTCG threshold crossing (lots near threshold)
    eq_months = settings.get("tax_rules", {}).get("equity_stcg_months", 12)
    for t in cache.tax_lots:
        hm = t.get("holding_months", 0)
        if t.get("tax_category") == "LTCG" and eq_months <= hm <= eq_months + 1:
            alerts.append(f"LTCG — {t['security_id']} lot now held {hm} months")
    return alerts


async def start_handler(update, context):
    if not _authorized(update):
        return
    await update.message.reply_text(
        "Portfolio Bot\n\n"
        "/refresh — Run full pipeline\n"
        "/networth — Net worth summary\n"
        "/xirr — XIRR & benchmark alpha\n"
        "/allocation — Allocation & drift\n"
        "/tax — Tax summary & harvest candidates\n"
        "\nSend a .xlsx file to refresh from new CAS data."
    )


async def refresh_handler(update, context):
    if not _authorized(update):
        return
    global _cache
    try:
        lock_fd = open(_config["lock_path"], "w")
        fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except (IOError, OSError):
        await update.message.reply_text("Refresh already in progress.")
        return
    try:
        await update.message.reply_text("Refreshing...")
        from scripts.refresh import run_refresh
        data = run_refresh()
        _cache = build_cache(data)
        _cache.alerts = _compute_alerts(_cache, _config["settings"])
        save_cache(_cache, _config["cache_path"])
        await update.message.reply_text(format_refresh_summary(_cache))
        xlsx_path = ROOT / "portfolio.xlsx"
        if xlsx_path.exists():
            await update.message.reply_document(document=open(xlsx_path, "rb"),
                                                filename="portfolio.xlsx",
                                                write_timeout=30)
    except Exception as e:
        logger.exception("Refresh failed")
        await update.message.reply_text(f"Refresh failed: {e}")
    finally:
        fcntl.flock(lock_fd, fcntl.LOCK_UN)
        lock_fd.close()


async def networth_handler(update, context):
    if not _authorized(update):
        return
    if _cache is None:
        await update.message.reply_text("No data. Run /refresh first.")
        return
    await update.message.reply_text(format_networth(_cache))


async def xirr_handler(update, context):
    if not _authorized(update):
        return
    if _cache is None:
        await update.message.reply_text("No data. Run /refresh first.")
        return
    await update.message.reply_text(format_xirr(_cache))


async def allocation_handler(update, context):
    if not _authorized(update):
        return
    if _cache is None:
        await update.message.reply_text("No data. Run /refresh first.")
        return
    await update.message.reply_text(format_allocation(_cache))


async def tax_handler(update, context):
    if not _authorized(update):
        return
    if _cache is None:
        await update.message.reply_text("No data. Run /refresh first.")
        return
    await update.message.reply_text(format_tax(_cache))
