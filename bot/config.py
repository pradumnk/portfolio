"""Bot configuration — reads from config/settings.yaml."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_bot_config() -> dict:
    """Load bot config from settings.yaml + env vars."""
    import yaml
    config_path = ROOT / "config" / "settings.yaml"
    with open(config_path) as f:
        settings = yaml.safe_load(f)
    telegram = settings.get("telegram", {})
    return {
        "bot_token": os.environ.get("PORTFOLIO_BOT_TOKEN", telegram.get("bot_token", "")),
        "chat_ids": _parse_chat_ids(telegram.get("chat_id", "")),
        "data_dir": ROOT / "data",
        "raw_dir": ROOT / "data" / "raw",
        "cache_path": ROOT / "data" / ".portfolio_cache.json",
        "lock_path": ROOT / "data" / ".refresh.lock",
        "history_path": ROOT / "data" / "history.csv",
        "output_path": ROOT / "portfolio.xlsx",
        "benchmarks_dir": str(ROOT / "data" / "raw" / "benchmarks"),
        "settings": settings,
    }


def _parse_chat_ids(value) -> set[int]:
    if isinstance(value, int):
        return {value}
    if isinstance(value, str) and value.strip() and not value.startswith("REPLACE"):
        return {int(value.strip())}
    if isinstance(value, list):
        return {int(v) for v in value}
    return set()
