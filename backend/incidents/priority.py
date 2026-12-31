from math import log1p

from .policy import BANDS, PRIORITY_VERSION, PRIORITY_WEIGHTS, SEVERITY, SERVICES, URGENCY


def band(score):
    if score >= 80:
        return "Urgent"
    if score >= 60:
        return "High"
    if score >= 35:
        return "Medium"
    return "Low"


def higher(left, right):
    return max(left, right, key=BANDS.index)


def score_priority(*, severity, service, urgency, reporters, detected_at, now, state="Open", override=None):
    count = len({reporter for reporter in reporters if reporter})
    hours = max(0, (now - detected_at).total_seconds() / 3600)
    values = {
        "severity": SEVERITY[severity],
        "criticality": SERVICES[service],
        "impact": 100 * min(1, log1p(count) / log1p(300)),
        "urgency": URGENCY[urgency],
        "age": min(100, hours / 48 * 100),
    }
    components = {
        name: {"value": value, "weight": PRIORITY_WEIGHTS[name], "points": value * PRIORITY_WEIGHTS[name]}
        for name, value in values.items()
    }
    score = sum(component["points"] for component in components.values())
    base = band(score)
    age_floor = None
    if state != "Resolved":
        age_floor = "High" if hours >= 96 else "Medium" if hours >= 48 else None
    computed = higher(base, age_floor) if age_floor else base
    applied = override if state != "Resolved" and override and now < override["expires_at"] else None
    effective = applied["band"] if applied else computed
    if age_floor:
        effective = higher(effective, age_floor)
    critical_floor = "Urgent" if service == "live_exam" and SEVERITY[severity] >= 80 and state != "Resolved" else None
    if critical_floor:
        effective = higher(effective, critical_floor)
    return {
        "version": PRIORITY_VERSION, "score": score, "base_band": base, "computed_band": computed,
        "effective_band": effective, "age_floor": age_floor, "critical_floor": critical_floor,
        "components": components, "reporter_count": count, "hours_open": hours,
        "override": {**applied, "expires_at": applied["expires_at"].isoformat()} if applied else None,
        "as_of": now.isoformat(),
    }
