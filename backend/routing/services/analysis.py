"""Puts everything together: routes -> checkpoints -> weather -> risk -> recommendation."""
from datetime import timedelta

from . import geo, recommend, risk, tomtom, weather

HEAT_HOURS = 48


def _assess(series, when, load_lb):
    w = weather.at(series, when)
    result = risk.assess_checkpoint(w["wind_mph"], w["rain_in_hr"], w["snow_in_hr"], load_lb)
    return w, result


def analyze(origin, destination, depart_at, load_lb):
    raw_routes = tomtom.fetch_routes(origin, destination, depart_at)
    if not raw_routes:
        return None

    # 1) checkpoints for every route
    built = []
    for r in raw_routes:
        cps, interval, total_miles = geo.build_checkpoints(r["points"], r["duration_s"], depart_at)
        built.append((r, cps, interval, total_miles))

    # 2) one batch of weather lookups for all checkpoints of all routes
    all_coords = [(c["lat"], c["lon"]) for _, cps, _, _ in built for c in cps]
    all_series = weather.get_series(all_coords)

    # 3) risk at each checkpoint, using the weather at the truck's arrival time
    routes = []
    offset = 0
    for route_id, (r, cps, interval, total_miles) in enumerate(built):
        out_cps = []
        for c in cps:
            series = all_series[offset]
            offset += 1
            w, res = _assess(series, c["eta"], load_lb)
            out_cps.append(
                {
                    "index": c["index"],
                    "mile": c["mile"],
                    "lat": round(c["lat"], 5),
                    "lon": round(c["lon"], 5),
                    "eta": c["eta"].isoformat(),
                    "segment_miles": c["segment_miles"],
                    **w,
                    "level": res.level,
                    "label": res.label,
                    "load_rule": res.load_rule,
                }
            )
        miles, avg, worst = recommend.summarize_route(out_cps)
        routes.append(
            {
                "id": route_id,
                "distance_miles": round(total_miles, 1),
                "duration_hours": round(r["duration_s"] / 3600, 2),
                "arrival": out_cps[-1]["eta"],
                "interval_miles": interval,
                "geometry": [[round(la, 5), round(lo, 5)] for la, lo in geo.simplify(r["points"])],
                "checkpoints": out_cps,
                "risk_miles": miles,
                "avg_risk": avg,
                "worst_level": worst,
                "worst_label": risk.LEVEL_NAMES[worst],
            }
        )

    best_id, reason, warning = recommend.pick_best(routes)

    # 4) heatmap: risk at each corridor point for each hour after departure (0..48)
    heat_points = []
    seen = {}
    offset = 0
    for _, cps, _, _ in built:
        for c in cps:
            series = all_series[offset]
            offset += 1
            key = (round(c["lat"], 2), round(c["lon"], 2))
            if key in seen:
                continue
            seen[key] = True
            levels = []
            for h in range(HEAT_HOURS + 1):
                _, res = _assess(series, depart_at + timedelta(hours=h), load_lb)
                levels.append(res.level)
            heat_points.append({"lat": round(c["lat"], 4), "lon": round(c["lon"], 4), "levels": levels})

    return {
        "departure": depart_at.isoformat(),
        "load_lb": load_lb,
        "routes": routes,
        "recommended_id": best_id,
        "recommendation_reason": reason,
        "warning": warning,
        "heatmap": {"start": depart_at.isoformat(), "hours": HEAT_HOURS + 1, "points": heat_points},
    }
