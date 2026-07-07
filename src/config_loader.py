"""
config_loader.py
----------------
Loads YAML config files into typed model objects.
All loaders resolve paths relative to the project root (parent of src/).
"""
from pathlib import Path
import yaml
from src.models import Account, Security

CONFIG_DIR = Path(__file__).parent.parent / "config"


def _load_yaml(filename: str) -> dict:
    with open(CONFIG_DIR / filename) as f:
        return yaml.safe_load(f)


def load_accounts() -> dict[str, Account]:
    """Load config/accounts.yaml → dict keyed by account id."""
    data = _load_yaml("accounts.yaml")
    return {
        a["id"]: Account(
            id=a["id"],
            name=a["name"],
            type=a["type"],
            institution=a["institution"],
            owner=a["owner"],
            country=a["country"],
            currency=a["currency"],
            liquidity=a["liquidity"],
        )
        for a in data["accounts"]
    }


def load_securities() -> dict[str, Security]:
    """Load config/securities.yaml → dict keyed by security id."""
    data = _load_yaml("securities.yaml")
    return {
        s["id"]: Security(
            id=s["id"],
            name=s["name"],
            type=s["type"],
            asset_class=s["asset_class"],
            sub_asset_class=s.get("sub_asset_class", ""),
            geography=s.get("geography", "IN"),
            employer_stock=s.get("employer_stock", False),
            liquidity=s.get("liquidity", "Liquid"),
            isin=s.get("isin"),
            ticker=s.get("ticker"),
            benchmark=s.get("benchmark"),
            exit_load_days=s.get("exit_load_days"),
        )
        for s in data["securities"]
    }


def load_settings() -> dict:
    """Load config/settings.yaml → raw dict (used by engines and refresh script)."""
    return _load_yaml("settings.yaml")
