"""Format portfolio data for Telegram messages."""
import math


def format_inr(value: float) -> str:
    """Format INR value for display."""
    if abs(value) >= 1_00_00_000:
        return f"{value / 1_00_00_000:,.2f} Cr"
    if abs(value) >= 1_00_000:
        return f"{value / 1_00_000:,.2f} L"
    return f"{value:,.0f}"


def format_pct(value: float) -> str:
    if isinstance(value, float) and math.isnan(value):
        return "N/A"
    return f"{value * 100:.1f}%"


def format_networth(cache) -> str:
    return (
        f"Net Worth:    {format_inr(cache.net_worth)}\n"
        f"Investable:   {format_inr(cache.investable)}\n"
        f"Retirement:   {format_inr(cache.retirement)}"
    )


def format_xirr(cache) -> str:
    line = f"XIRR — India: {format_pct(cache.xirr_india)}"
    bm = cache.weighted_benchmark_xirr
    if not (isinstance(bm, float) and math.isnan(bm)):
        line += f" (Benchmark: {format_pct(bm)}, Alpha: {format_pct(cache.weighted_alpha)})"
    return line + f"\nXIRR — US: {format_pct(cache.xirr_us)}"


def format_allocation(cache) -> str:
    lines = ["Allocation:"]
    for a in cache.allocation:
        flag = " — DRIFT" if a.get("rebalance_flag") else ""
        rebal = ""
        amt = a.get("rebalance_amount", 0)
        if amt != 0:
            rebal = f"  ({format_inr(abs(amt))} {'buy' if amt > 0 else 'sell'})"
        lines.append(
            f"  {a['asset_class']:20s} {a['current_weight']*100:5.1f}% "
            f"(target {a['target_weight']*100:.0f}%){flag}{rebal}"
        )
    return "\n".join(lines)


def format_tax(cache) -> str:
    lines = ["Tax Summary", ""]

    # Current FY realised gains only (latest FY)
    capital_gains = getattr(cache, "capital_gains", [])
    if capital_gains:
        cg = capital_gains[-1]  # latest FY
        stcg = cg.get('stcg_111a', 0) + cg.get('foreign_stcg', 0)
        ltcg = cg.get('ltcg_112a', 0) + cg.get('foreign_ltcg', 0)
        lines.append(f"Realised Gains — FY {cg['fy']}")
        lines.append(f"  STCG: {format_inr(stcg)}  |  LTCG: {format_inr(ltcg)}")
        lines.append(f"  Exemption used: {format_inr(cg.get('exemption', 0))} / 1,25,000")
        lines.append(f"  Net Taxable: {format_inr(cg.get('net_taxable', 0))}")
        lines.append("")

    # Harvest recommendations — actionable items
    hp = getattr(cache, "harvest_plan", {})
    if hp:
        gain_count = hp.get("gain_harvest_count", 0)
        gain_total = hp.get("gain_harvest_total", 0)
        if gain_count > 0:
            tax_saved = gain_total * 0.125
            lines.append("LTCG Exemption Utilisation")
            lines.append(f"  Bookable LTCG: {format_inr(gain_total)} ({gain_count} securities)")
            lines.append(f"  Tax saved: up to {format_inr(tax_saved)} (sell & rebuy)")
            lines.append("")
        if hp.get('lots_count', 0) > 0:
            lines.append("Loss Harvesting")
            lines.append(f"  Harvestable loss: {format_inr(hp.get('harvestable_loss', 0))} "
                          f"({hp.get('lots_count', 0)} securities)")
            if hp.get("action_needed"):
                lines.append(f"  Action needed — harvest to reduce taxable LTCG")
            lines.append("")

    return "\n".join(lines)


def format_refresh_summary(cache) -> str:
    """Feature A — post-refresh summary."""
    lines = [f"Portfolio Refresh — {cache.as_of_date}", "", format_networth(cache), "", format_xirr(cache), ""]
    drifted = [a for a in cache.allocation if a.get("rebalance_flag")]
    if drifted:
        lines.append("Allocation Drift:")
        for a in drifted:
            sign = "+" if a["drift"] > 0 else ""
            lines.append(f"  {a['asset_class']:20s} {sign}{a['drift']*100:.1f}%")
        lines.append("")
    if cache.alerts:
        lines.append("Alerts:")
        for alert in cache.alerts:
            lines.append(f"  {alert}")
    return "\n".join(lines)


def format_monthly_digest(cache, history: list[dict]) -> str:
    """Feature H — monthly digest with month-over-month delta."""
    lines = [f"Monthly Portfolio Digest — {cache.as_of_date}", ""]
    nw_line = f"Net Worth:  {format_inr(cache.net_worth)}"
    inv_line = f"Investable: {format_inr(cache.investable)}"
    if len(history) >= 2:
        prev = history[-2]
        nw_delta = cache.net_worth - float(prev.get("NetWorth", 0))
        inv_delta = cache.investable - float(prev.get("Investable", 0))
        nw_line += f"  ({'+' if nw_delta >= 0 else ''}{format_inr(nw_delta)})"
        inv_line += f"  ({'+' if inv_delta >= 0 else ''}{format_inr(inv_delta)})"
    lines.extend([nw_line, inv_line, "", format_xirr(cache), "", format_allocation(cache)])
    return "\n".join(lines)


def format_tax_harvest_reminder(cache) -> str:
    """Feature F — FY-end tax harvest reminder."""
    ltcg = [t for t in cache.tax_lots if t.get("tax_category") == "LTCG"]
    harvestable = [t for t in ltcg if t.get("unrealized_gain", 0) < 0]
    total_loss = sum(t.get("unrealized_gain", 0) for t in harvestable)
    stcg_gain = sum(t.get("unrealized_gain", 0) for t in cache.tax_lots
                    if t.get("tax_category") == "STCG" and t.get("unrealized_gain", 0) > 0)
    lines = ["Tax Harvest Window", ""]
    if harvestable:
        lines.append("Unrealised losses available for harvest:")
        for t in sorted(harvestable, key=lambda x: x.get("unrealized_gain", 0)):
            lines.append(f"  {t['security_id']}: {format_inr(t['unrealized_gain'])}")
        lines.append(f"  Total harvestable loss: {format_inr(total_loss)}")
    else:
        lines.append("No unrealised losses available for harvest.")
    lines.extend(["", f"Realised STCG this FY: {format_inr(stcg_gain)}",
                  "Consider harvesting to offset gains before 31-Mar."])
    return "\n".join(lines)
