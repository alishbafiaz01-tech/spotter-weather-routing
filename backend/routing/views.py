from datetime import datetime, timezone

from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .services import analysis, geo, tomtom, weather


@api_view(["GET"])
def health(request):
    """Tiny endpoint so the frontend can confirm the backend is alive."""
    return Response({"status": "ok"})


@api_view(["GET"])
def geocode(request):
    """GET /api/geocode/?q=Chicago -> list of matching places."""
    query = request.query_params.get("q", "").strip()
    if len(query) < 2:
        return Response({"error": "Type at least 2 characters"}, status=status.HTTP_400_BAD_REQUEST)
    try:
        return Response({"places": tomtom.geocode(query)})
    except tomtom.TomTomError as exc:
        return Response({"error": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)


@api_view(["POST"])
def routes_preview(request):
    """POST /api/routes/preview/

    Body: {"origin": {"lat": .., "lon": ..}, "destination": {"lat": .., "lon": ..},
           "departure": "2026-12-12T08:00:00Z"}   (departure is optional)

    Returns up to 3 routes, each with checkpoints and arrival times.
    (Weather and risk are added in the next step.)
    """
    data = request.data
    try:
        origin = (float(data["origin"]["lat"]), float(data["origin"]["lon"]))
        destination = (float(data["destination"]["lat"]), float(data["destination"]["lon"]))
    except (KeyError, TypeError, ValueError):
        return Response(
            {"error": "origin and destination need lat and lon numbers"},
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:
        depart_at = geo.parse_departure(data["departure"]) if data.get("departure") else datetime.now(timezone.utc)
    except ValueError:
        return Response({"error": "departure must be like 2026-12-12T08:00:00Z"}, status=status.HTTP_400_BAD_REQUEST)

    try:
        raw_routes = tomtom.fetch_routes(origin, destination, depart_at)
    except tomtom.TomTomError as exc:
        return Response({"error": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

    if not raw_routes:
        return Response({"error": "No route found between these places"}, status=status.HTTP_404_NOT_FOUND)

    routes = []
    for i, r in enumerate(raw_routes):
        checkpoints, interval, total_miles = geo.build_checkpoints(r["points"], r["duration_s"], depart_at)
        routes.append(
            {
                "id": i,
                "distance_miles": round(total_miles, 1),
                "duration_hours": round(r["duration_s"] / 3600, 2),
                "interval_miles": interval,
                "geometry": [[lat, lon] for lat, lon in r["points"]],
                "checkpoints": [{**c, "eta": c["eta"].isoformat()} for c in checkpoints],
            }
        )
    return Response({"routes": routes})


@api_view(["POST"])
def analyze(request):
    """POST /api/analyze/

    Body: {"origin": {"lat","lon"}, "destination": {"lat","lon"},
           "departure": "2026-12-12T08:00:00Z", "load_lb": 42000}
    Returns 3 routes with checkpoints, weather risk, a recommendation and heatmap data.
    """
    data = request.data
    try:
        origin = (float(data["origin"]["lat"]), float(data["origin"]["lon"]))
        destination = (float(data["destination"]["lat"]), float(data["destination"]["lon"]))
        load_lb = float(data["load_lb"])
    except (KeyError, TypeError, ValueError):
        return Response(
            {"error": "origin, destination (lat/lon) and load_lb are required numbers"},
            status=status.HTTP_400_BAD_REQUEST,
        )
    if load_lb < 0 or load_lb > 200000:
        return Response({"error": "load_lb must be between 0 and 200000"}, status=status.HTTP_400_BAD_REQUEST)

    try:
        depart_at = geo.parse_departure(data["departure"]) if data.get("departure") else datetime.now(timezone.utc)
    except ValueError:
        return Response({"error": "departure must be like 2026-12-12T08:00:00Z"}, status=status.HTTP_400_BAD_REQUEST)

    try:
        result = analysis.analyze(origin, destination, depart_at, load_lb)
    except tomtom.TomTomError as exc:
        return Response({"error": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)
    except weather.WeatherError as exc:
        return Response({"error": str(exc)}, status=status.HTTP_502_BAD_GATEWAY)

    if result is None:
        return Response({"error": "No route found between these places"}, status=status.HTTP_404_NOT_FOUND)
    return Response(result)
