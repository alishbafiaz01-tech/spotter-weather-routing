"""Talks to TomTom: place search (geocoding) and truck routes."""
import os

import requests

ROUTING_URL = "https://api.tomtom.com/routing/1/calculateRoute/{origin}:{destination}/json"
GEOCODE_URL = "https://api.tomtom.com/search/2/geocode/{query}.json"


class TomTomError(Exception):
    """Something went wrong while calling TomTom (shown to the user as a message)."""


def _key():
    key = os.environ.get("TOMTOM_KEY")
    if not key:
        raise TomTomError("TOMTOM_KEY is missing in backend/.env")
    return key


# Middle of the USA: only used to rank results (nearer places first)
BIAS_LAT, BIAS_LON = 39.5, -98.35


def _geocode_call(query, limit, entity_types=None):
    params = {"key": _key(), "limit": limit, "countrySet": "US,CA", "lat": BIAS_LAT, "lon": BIAS_LON}
    if entity_types:
        params["entityTypeSet"] = entity_types
    resp = requests.get(
        GEOCODE_URL.format(query=requests.utils.quote(query)),
        params=params,
        timeout=20,
    )
    if resp.status_code != 200:
        raise TomTomError(f"Geocoding failed (HTTP {resp.status_code})")
    places = []
    seen = set()
    for item in resp.json().get("results", []):
        label = item.get("address", {}).get("freeformAddress", query)
        if label in seen:
            continue
        seen.add(label)
        places.append({"label": label, "lat": item["position"]["lat"], "lon": item["position"]["lon"]})
    return places


def geocode(query, limit=6):
    """Turn text like 'Denver, CO' into a short list of places with coordinates.

    Cities and towns come first. Anything with a number in it (like '123 Main St'),
    or a search with no city match, falls back to a full address search.
    """
    looks_like_address = any(ch.isdigit() for ch in query)
    if not looks_like_address:
        places = _geocode_call(query, limit, "Municipality")
        if places:
            return places
    return _geocode_call(query, limit)


def fetch_routes(origin, destination, depart_at=None):
    """Ask TomTom for the best route plus up to 2 alternatives.

    origin / destination are (lat, lon) pairs.
    Returns a list of dicts: distance_m, duration_s, points [(lat, lon), ...]
    """
    params = {
        "key": _key(),
        "maxAlternatives": 2,
        "travelMode": "truck",
        "vehicleCommercial": "true",
        "routeRepresentation": "polyline",
    }
    if depart_at is not None:
        params["departAt"] = depart_at.strftime("%Y-%m-%dT%H:%M:%SZ")

    url = ROUTING_URL.format(
        origin=f"{origin[0]},{origin[1]}",
        destination=f"{destination[0]},{destination[1]}",
    )
    resp = requests.get(url, params=params, timeout=60)
    if resp.status_code != 200:
        raise TomTomError(f"Routing failed (HTTP {resp.status_code})")

    routes = []
    for r in resp.json().get("routes", []):
        points = []
        for leg in r["legs"]:
            points.extend((p["latitude"], p["longitude"]) for p in leg["points"])
        routes.append(
            {
                "distance_m": r["summary"]["lengthInMeters"],
                "duration_s": r["summary"]["travelTimeInSeconds"],
                "points": points,
            }
        )
    return routes
