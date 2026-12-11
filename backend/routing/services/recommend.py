"""Summaries of risk per route, and picking the best route."""

LEVEL_KEYS = ["low", "moderate", "high", "severe", "no_travel"]


def summarize_route(checkpoints):
    """Miles at each risk level, average risk (0-4), and the worst level."""
    miles = {k: 0.0 for k in LEVEL_KEYS}
    weighted = 0.0
    total = 0.0
    for c in checkpoints:
        miles[LEVEL_KEYS[c["level"]]] += c["segment_miles"]
        weighted += c["level"] * c["segment_miles"]
        total += c["segment_miles"]
    avg = weighted / total if total else 0.0
    worst = max(c["level"] for c in checkpoints)
    return {k: round(v, 1) for k, v in miles.items()}, round(avg, 2), worst


def _key(route):
    m = route["risk_miles"]
    # Order from the assignment, with No Travel miles first (worse than Severe):
    # 1) fewest Severe miles  2) fewest High miles  3) lowest average risk  4) shortest time
    return (m["no_travel"], m["severe"], m["high"], route["avg_risk"], route["duration_hours"])


_CRITERIA = [
    ("No Travel miles", lambda r: r["risk_miles"]["no_travel"], "mi"),
    ("Severe miles", lambda r: r["risk_miles"]["severe"], "mi"),
    ("High miles", lambda r: r["risk_miles"]["high"], "mi"),
    ("average risk", lambda r: r["avg_risk"], ""),
    ("travel time", lambda r: r["duration_hours"], "h"),
]


def pick_best(routes):
    """Returns (best_route_id, reason_text, warning_text_or_empty)."""
    ordered = sorted(routes, key=_key)
    best = ordered[0]

    warning = ""
    if best["risk_miles"]["no_travel"] > 0:
        warning = "Every route has No Travel weather. Consider a different departure time."

    if len(ordered) == 1:
        return best["id"], "Only one route was available.", warning

    second = ordered[1]
    for name, getter, unit in _CRITERIA:
        a, b = getter(best), getter(second)
        if a != b:
            suffix = f" {unit}" if unit else ""
            if name == "travel time":
                reason = f"Same weather risk as the alternatives, and the shortest travel time ({a}{suffix} vs {b}{suffix})."
            elif name == "average risk":
                reason = f"Lowest average risk ({a} vs {b} on the next best route)."
            else:
                reason = f"Fewest {name} ({a}{suffix} vs {b}{suffix} on the next best route)."
            return best["id"], reason, warning
    return best["id"], "Routes are equivalent; picked the first one.", warning
