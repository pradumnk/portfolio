#!/usr/bin/env python3
"""
scripts/retirement_cron.py — Auto-fill EPF/NPS monthly contributions.

Runs via system cron on 14th and 15th at 8 PM:
  0 20 14,15 * * cd /path/to/apps/portfolio && python3 scripts/retirement_cron.py

Reads config from config/settings.yaml (retirement_auto_fill section).
Sends Telegram notification on success/failure.
"""
import csv
import io
import os
import sys
import requests
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

CONFIG_DIR = ROOT / "config"
DATA_RAW = ROOT / "data" / "raw"
ENV_PATH = ROOT / ".env"


def _load_config():
    import yaml
    with open(CONFIG_DIR / "settings.yaml") as f:
        return yaml.safe_load(f)


def _load_env():
    """Load .env file into a dict."""
    env = {}
    if ENV_PATH.exists():
        for line in ENV_PATH.read_text().splitlines():
            line = line.strip()
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def _should_run(config: dict, today: date) -> bool:
    valid_until = config.get("valid_until", "")
    if valid_until:
        cutoff = datetime.strptime(valid_until, "%Y-%m-%d").date()
        return today <= cutoff
    return True


def _read_last_month(path: Path) -> dict | None:
    """Read the last row from a retirement CSV."""
    if not path.exists():
        return None
    text = path.read_text(encoding="utf-8-sig").strip()
    if not text or text.count("\n") == 0:  # header only
        return None
    reader = csv.DictReader(io.StringIO(text))
    rows = list(reader)
    return rows[-1] if rows else None


def _month_str(d: date) -> str:
    return d.replace(day=1).isoformat()


def _append_epf_row(path: Path, config: dict, today: date) -> dict | None:
    """Append EPF row for current month. Returns summary dict or None if dedup."""
    month = _month_str(today)
    last = _read_last_month(path)

    if last and last.get("Month", "").strip() == month:
        return None  # already exists

    employee = config["monthly_employee"]
    employer = config["monthly_employer"]
    prev_balance = float(last["ClosingBalance"]) if last else 0.0
    closing = prev_balance + employee + employer

    # Ensure file has header
    if not path.exists() or path.stat().st_size == 0:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("Month,EmployeeContribution,EmployerContribution,Interest,ClosingBalance,Notes\n")

    with open(path, "a") as f:
        f.write(f"{month},{employee},{employer},0,{closing:.2f},auto\n")

    return {"contribution": employee + employer, "closing_balance": closing}


def _fetch_nps_nav(scheme_id: str) -> tuple[float, date]:
    """Fetch latest NPS NAV from npstrust.org.in."""
    url = f"https://www.npstrust.org.in/nav-report-excel?schemeId={scheme_id}"
    resp = requests.get(url, timeout=15)
    resp.raise_for_status()
    lines = resp.text.strip().splitlines()
    for i, line in enumerate(lines):
        if "NAV" in line.upper() and "DATE" in line.upper():
            reader = csv.DictReader(lines[i:])
            rows = list(reader)
            if rows:
                last = rows[-1]
                nav_col = [k for k in last.keys() if "nav" in k.lower()][0]
                date_col = [k for k in last.keys() if "date" in k.lower()][0]
                nav = float(last[nav_col].strip())
                nav_date = datetime.strptime(last[date_col].strip(), "%d-%b-%Y").date()
                return nav, nav_date
    raise RuntimeError(f"Could not parse NPS NAV for scheme {scheme_id}")


def _append_nps_row(path: Path, config: dict, today: date) -> dict | None:
    """Append NPS row. Returns summary dict or None if dedup."""
    month = _month_str(today)
    last = _read_last_month(path)

    if last and last.get("Month", "").strip() == month:
        return None

    employee = config["monthly_employee"]
    nav, nav_date = _fetch_nps_nav(config["scheme_id"])
    units = round(employee / nav, 4)

    prev_units = float(last.get("CumulativeUnits", "0")) if last else 0.0
    cum_units = prev_units + units
    corpus = round(cum_units * nav, 2)

    if not path.exists() or path.stat().st_size == 0:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            "Month,EmployeeContribution,EmployerContribution,VoluntaryContribution,"
            "ClosingBalance,Scheme,Notes,NAV,Units,CumulativeUnits\n"
        )

    with open(path, "a") as f:
        f.write(
            f"{month},{employee},{config.get('monthly_employer', 0)},0,"
            f"{corpus:.2f},{config['scheme_id']},auto,"
            f"{nav:.4f},{units:.4f},{cum_units:.4f}\n"
        )

    return {"contribution": employee, "nav": nav, "units": units, "corpus": corpus}


def _build_message(epf_result: dict | None, nps_result: dict | None, today: date) -> str:
    month_name = today.strftime("%B %Y")
    lines = [f"EPF/NPS Auto-Fill — {month_name}", ""]

    if epf_result:
        lines.append(
            f"EPF: +{epf_result['contribution']:,.0f} "
            f"(closing: {epf_result['closing_balance']:,.0f})"
        )
    if nps_result:
        lines.append(
            f"NPS: +{nps_result['contribution']:,.0f} | "
            f"NAV {nps_result['nav']:.2f} | "
            f"Units {nps_result['units']:.1f} "
            f"(corpus: {nps_result['corpus']:,.0f})"
        )
    return "\n".join(lines)


def _build_failure_message(epf_ok: bool, nps_error: str | None, today: date) -> str:
    month_name = today.strftime("%B %Y")
    lines = [f"EPF/NPS auto-fill — NAV fetch failed for {month_name}."]
    if epf_ok:
        lines.append("EPF row added. NPS skipped — retry tomorrow or update manually.")
    if nps_error:
        lines.append(f"Error: {nps_error}")
    return "\n".join(lines)


def _send_telegram(token: str, chat_id: str, message: str):
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    requests.post(url, json={"chat_id": chat_id, "text": message}, timeout=10)


def main():
    today = date.today()
    settings = _load_config()
    config = settings.get("retirement_auto_fill", {})

    if not config:
        print("No retirement_auto_fill config found.")
        return

    if not _should_run(config, today):
        print(f"Past valid_until ({config.get('valid_until')}). Skipping.")
        return

    epf_config = config.get("epf", {})
    nps_config = config.get("nps", {})

    epf_result = None
    nps_result = None
    nps_error = None

    if epf_config:
        epf_path = DATA_RAW / "epf" / "epf.csv"
        epf_result = _append_epf_row(epf_path, epf_config, today)
        if epf_result:
            print(f"EPF row appended: +{epf_result['contribution']}")
        else:
            print("EPF: already exists for this month, skipped.")

    if nps_config:
        nps_path = DATA_RAW / "nps" / "nps.csv"
        try:
            nps_result = _append_nps_row(nps_path, nps_config, today)
            if nps_result:
                print(f"NPS row appended: NAV {nps_result['nav']}")
            else:
                print("NPS: already exists for this month, skipped.")
        except Exception as e:
            nps_error = str(e)
            print(f"NPS NAV fetch failed: {e}")

    # Send Telegram notification
    env = _load_env()
    token = env.get("PORTFOLIO_BOT_TOKEN") or os.environ.get("PORTFOLIO_BOT_TOKEN", "")
    telegram_config = settings.get("telegram", {})
    chat_id = str(telegram_config.get("chat_id", ""))

    if token and chat_id:
        if nps_error:
            msg = _build_failure_message(epf_result is not None, nps_error, today)
        elif epf_result or nps_result:
            msg = _build_message(epf_result, nps_result, today)
        else:
            msg = None  # both skipped (dedup), no notification needed

        if msg:
            try:
                _send_telegram(token, chat_id, msg)
                print("Telegram notification sent.")
            except Exception as e:
                print(f"Telegram send failed: {e}")
    else:
        print("Telegram not configured. Skipping notification.")


if __name__ == "__main__":
    main()
