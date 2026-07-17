def gauge_percent(actual, target, cap=150):
    """Convert actual/target into a 0-100 gauge fill, capped so gauges don't overflow past 'cap'% of target."""
    if not target:
        return 0
    pct = (actual / target) * 100
    return max(0, min(pct, cap)) / cap * 100


# ams/analysis.py
def analyze_performance(actual, target, prior_actual=None, peer_values=None, higher_is_better=True):
    notes = []
    tag = "neutral"
    peer_avg = None

    if target:
        pct = (actual / target) * 100 if target else 0
        met_target = (actual >= target) if higher_is_better else (actual <= target)
        if met_target:
            notes.append(f"{pct:.0f}% of target — target met")
            tag = "positive"
        else:
            gap = abs(target - actual)
            notes.append(f"{pct:.0f}% of target — short by {gap:,.0f}")
            tag = "negative"
    else:
        notes.append("no target set")

    change_pct = None
    if prior_actual is not None and prior_actual != 0:
        change_pct = ((actual - prior_actual) / prior_actual) * 100
        improving = (change_pct > 0) if higher_is_better else (change_pct < 0)
        direction = "up" if change_pct > 0 else "down" if change_pct < 0 else "flat"
        notes.append(f"{direction} {abs(change_pct):.0f}% vs previous period")
        if tag == "negative" and improving:
            tag = "neutral"
        elif tag == "positive" and not improving and change_pct != 0:
            tag = "neutral"

    rank = None
    if peer_values:
        peer_avg = sum(peer_values) / len(peer_values)
        all_values = sorted(peer_values + [actual], reverse=higher_is_better)
        rank = all_values.index(actual) + 1
        notes.append(f"rank {rank} of {len(all_values)} officers")
        if rank == 1:
            tag = "positive"
        elif rank == len(all_values):
            tag = "negative" if tag != "positive" else tag

    verdict = "Advanced" if tag == "positive" else "Behind" if tag == "negative" else "Steady"

    return {
        "verdict": verdict,
        "tag": tag,
        "detail": "; ".join(notes),
        # raw numbers for the interactive comparison chart
        "actual": actual,
        "target": target,
        "prior_actual": prior_actual,
        "peer_avg": peer_avg,
        "rank": rank,
        "change_pct": change_pct,
    }
    #