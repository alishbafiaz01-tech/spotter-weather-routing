"""Map math: distances along a route, and checkpoints with arrival times."""
import math
from datetime import datetime, timedelta

METERS_PER_MILE = 1609.344
EARTH_RADIUS_M = 6371008.8


def haversine_m(lat1, lon1, lat2, lon2):
    """Straight-line distance in meters between two lat/lon points."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(a))


def cumulative_miles(points):
    """For each (lat, lon) point, the miles travelled from the start of the route."""
    result = [0.0]
    for i in range(1, len(points)):
        step = haversine_m(points[i - 1][0], points[i - 1][1], points[i][0], points[i][1])
        result.append(result[-1] + step / METERS_PER_MILE)
    return result


def choose_interval_miles(total_miles):
    """Short trips are checked more often than long trips."""
    if total_miles < 150:
        return 10
    if total_miles < 500:
        return 25
    return 50


def point_at_mile(points, cum_miles, target_mile):
    """The (lat, lon) located target_mile miles along the route."""
    if target_mile <= 0:
        return points[0]
    if target_mile >= cum_miles[-1]:
        return points[-1]
    # binary search for the segment that contains target_mile
    lo, hi = 0, len(cum_miles) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if cum_miles[mid] <= target_mile:
            lo = mid
        else:
            hi = mid
    span = cum_miles[hi] - cum_miles[lo]
    frac = 0 if span == 0 else (target_mile - cum_miles[lo]) / span
    lat = points[lo][0] + (points[hi][0] - points[lo][0]) * frac
    lon = points[lo][1] + (points[hi][1] - points[lo][1]) * frac
    return (lat, lon)


def build_checkpoints(points, duration_s, depart_at, interval_miles=None):
    """Walk along the route and create a checkpoint every `interval_miles`.

    Each checkpoint has:
      mile            how far from the start
      lat, lon        where it is
      eta             when the truck is expected to be there
      segment_miles   how many route miles this checkpoint "speaks for"
                      (half the gap before it + half the gap after it)

    Simple assumption for now: the truck drives at the same average speed
    for the whole trip, so time is proportional to distance.
    """
    cum = cumulative_miles(points)
    total_miles = cum[-1]
    if interval_miles is None:
        interval_miles = choose_interval_miles(total_miles)

    marks = []
    m = 0.0
    while m < total_miles:
        marks.append(m)
        m += interval_miles
    # always finish exactly at the destination
    if not marks or total_miles - marks[-1] > 0.01:
        marks.append(total_miles)
    else:
        marks[-1] = total_miles if len(marks) > 1 else marks[-1]

    checkpoints = []
    for i, mark in enumerate(marks):
        lat, lon = point_at_mile(points, cum, mark)
        frac = 0 if total_miles == 0 else mark / total_miles
        eta = depart_at + timedelta(seconds=duration_s * frac)
        lo = (marks[i - 1] + mark) / 2 if i > 0 else 0.0
        hi = (mark + marks[i + 1]) / 2 if i < len(marks) - 1 else total_miles
        checkpoints.append(
            {
                "index": i,
                "mile": round(mark, 2),
                "lat": lat,
                "lon": lon,
                "eta": eta,
                "segment_miles": round(hi - lo, 2),
            }
        )
    return checkpoints, interval_miles, total_miles


def parse_departure(value):
    """Turn an ISO text like 2026-12-12T08:00:00Z into a datetime (UTC-aware)."""
    from datetime import timezone

    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def simplify(points, max_points=1200):
    """Keep at most max_points points (evenly spread) so the map stays fast."""
    n = len(points)
    if n <= max_points:
        return list(points)
    step = (n - 1) / (max_points - 1)
    picked = [points[round(i * step)] for i in range(max_points)]
    picked[0], picked[-1] = points[0], points[-1]
    return picked
