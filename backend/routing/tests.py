from django.test import SimpleTestCase

from routing.services.risk import (
    LOW, MODERATE, HIGH, SEVERE, NO_TRAVEL,
    classify_wind, classify_rain, classify_snow, assess_checkpoint,
)


class RiskTests(SimpleTestCase):
    def test_wind_levels(self):
        self.assertEqual(classify_wind(24.9), LOW)
        self.assertEqual(classify_wind(25), MODERATE)
        self.assertEqual(classify_wind(35), HIGH)
        self.assertEqual(classify_wind(45), SEVERE)
        self.assertEqual(classify_wind(55), NO_TRAVEL)

    def test_rain_levels(self):
        self.assertEqual(classify_rain(0.09), LOW)
        self.assertEqual(classify_rain(0.10), MODERATE)
        self.assertEqual(classify_rain(0.25), HIGH)
        self.assertEqual(classify_rain(0.50), SEVERE)
        self.assertEqual(classify_rain(1.00), SEVERE)
        self.assertEqual(classify_rain(1.01), NO_TRAVEL)

    def test_snow_levels(self):
        self.assertEqual(classify_snow(0.4), LOW)
        self.assertEqual(classify_snow(0.5), MODERATE)
        self.assertEqual(classify_snow(1.0), HIGH)
        self.assertEqual(classify_snow(2.0), SEVERE)
        self.assertEqual(classify_snow(3.0), SEVERE)
        self.assertEqual(classify_snow(3.1), NO_TRAVEL)

    def test_worst_condition_wins(self):
        r = assess_checkpoint(wind_mph=10, rain_in_hr=0.3, snow_in_hr=0, load_lb=10000)
        self.assertEqual(r.level, HIGH)

    def test_load_rule_no_travel_any_load(self):
        r = assess_checkpoint(55, 0, 0, 1000)
        self.assertEqual(r.level, NO_TRAVEL)

    def test_load_rule_heavy_in_severe_wind(self):
        self.assertEqual(assess_checkpoint(50, 0, 0, 31000).level, NO_TRAVEL)
        self.assertEqual(assess_checkpoint(50, 0, 0, 30000).level, SEVERE)

    def test_load_rule_heavy_in_high_wind(self):
        self.assertEqual(assess_checkpoint(40, 0, 0, 41000).level, SEVERE)
        self.assertEqual(assess_checkpoint(40, 0, 0, 40000).level, HIGH)


# ---------------------------------------------------------------------------
# Checkpoint and ETA tests
# ---------------------------------------------------------------------------
from datetime import datetime, timezone
from unittest.mock import patch

from rest_framework.test import APIClient

from routing.services import geo


class CheckpointTests(SimpleTestCase):
    # A straight line going north: about 69 miles per degree of latitude
    LINE = [(40.0 + i * 0.1, -100.0) for i in range(0, 21)]  # roughly 138 miles
    START = datetime(2026, 12, 12, 8, 0, tzinfo=timezone.utc)

    def test_interval_choice(self):
        self.assertEqual(geo.choose_interval_miles(100), 10)
        self.assertEqual(geo.choose_interval_miles(300), 25)
        self.assertEqual(geo.choose_interval_miles(900), 50)

    def test_checkpoints_start_and_end(self):
        cps, interval, total = geo.build_checkpoints(self.LINE, 3 * 3600, self.START, 25)
        self.assertEqual(cps[0]["mile"], 0)
        self.assertEqual(cps[0]["eta"], self.START)
        self.assertAlmostEqual(cps[-1]["mile"], total, places=1)
        self.assertEqual(cps[-1]["eta"], datetime(2026, 12, 12, 11, 0, tzinfo=timezone.utc))
        self.assertEqual(interval, 25)

    def test_segment_miles_add_up_to_total(self):
        cps, _, total = geo.build_checkpoints(self.LINE, 3 * 3600, self.START, 25)
        self.assertAlmostEqual(sum(c["segment_miles"] for c in cps), total, delta=0.5)

    def test_eta_grows_along_route(self):
        cps, _, _ = geo.build_checkpoints(self.LINE, 3 * 3600, self.START, 25)
        etas = [c["eta"] for c in cps]
        self.assertEqual(etas, sorted(etas))

    def test_parse_departure(self):
        dt = geo.parse_departure("2026-12-12T08:00:00Z")
        self.assertEqual(dt, self.START)


class PreviewEndpointTests(SimpleTestCase):
    def test_preview_returns_routes_with_checkpoints(self):
        fake_routes = [
            {"distance_m": 220000, "duration_s": 9000, "points": [(40.0 + i * 0.1, -100.0) for i in range(0, 21)]},
            {"distance_m": 240000, "duration_s": 9900, "points": [(40.0 + i * 0.1, -100.5) for i in range(0, 21)]},
        ]
        with patch("routing.services.tomtom.fetch_routes", return_value=fake_routes):
            resp = APIClient().post(
                "/api/routes/preview/",
                {
                    "origin": {"lat": 40.0, "lon": -100.0},
                    "destination": {"lat": 42.0, "lon": -100.0},
                    "departure": "2026-12-12T08:00:00Z",
                },
                format="json",
            )
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(len(body["routes"]), 2)
        self.assertGreater(len(body["routes"][0]["checkpoints"]), 2)

    def test_preview_rejects_bad_input(self):
        resp = APIClient().post("/api/routes/preview/", {"origin": "Chicago"}, format="json")
        self.assertEqual(resp.status_code, 400)


# ---------------------------------------------------------------------------
# Weather, recommendation and full analysis tests
# ---------------------------------------------------------------------------
from django.core.cache import cache

from routing.services import recommend, weather


def fake_series(wind=10.0, rain_in=0.0, snow_in=0.0, hours=168):
    return {
        "start": datetime(2026, 12, 12, 0, 0, tzinfo=timezone.utc),
        "wind": [wind] * hours,
        "rain_in": [rain_in] * hours,
        "snow_in": [snow_in] * hours,
    }


class WeatherTests(SimpleTestCase):
    def setUp(self):
        cache.clear()

    def test_units_are_converted(self):
        fake_json = {
            "hourly": {
                "time": ["2026-12-12T00:00", "2026-12-12T01:00"],
                "wind_speed_10m": [30.0, 12.0],
                "rain": [2.54, 0.0],       # mm
                "showers": [0.0, 0.0],
                "snowfall": [5.08, None],  # cm
            }
        }

        class FakeResp:
            status_code = 200

            def json(self):
                return fake_json

        with patch("routing.services.weather.requests.get", return_value=FakeResp()):
            series = weather.get_series([(41.88, -87.63)])[0]
        w = weather.at(series, datetime(2026, 12, 12, 0, 10, tzinfo=timezone.utc))
        self.assertEqual(w["wind_mph"], 30.0)
        self.assertAlmostEqual(w["rain_in_hr"], 0.1, places=3)   # 2.54 mm = 0.1 in
        self.assertAlmostEqual(w["snow_in_hr"], 2.0, places=3)   # 5.08 cm = 2.0 in
        self.assertFalse(w["forecast_clamped"])

    def test_time_outside_forecast_is_flagged(self):
        s = fake_series(hours=24)
        w = weather.at(s, datetime(2026, 12, 20, 0, 0, tzinfo=timezone.utc))
        self.assertTrue(w["forecast_clamped"])


class RecommendTests(SimpleTestCase):
    @staticmethod
    def route(rid, severe=0, high=0, avg=0.0, hours=10.0, no_travel=0):
        return {
            "id": rid,
            "risk_miles": {"low": 0, "moderate": 0, "high": high, "severe": severe, "no_travel": no_travel},
            "avg_risk": avg,
            "duration_hours": hours,
        }

    def test_fewest_severe_wins_even_if_slower(self):
        best, _, _ = recommend.pick_best([self.route(0, severe=20, hours=8), self.route(1, severe=0, hours=12)])
        self.assertEqual(best, 1)

    def test_high_miles_break_severe_tie(self):
        best, _, _ = recommend.pick_best([self.route(0, high=50), self.route(1, high=10)])
        self.assertEqual(best, 1)

    def test_average_risk_breaks_next_tie(self):
        best, _, _ = recommend.pick_best([self.route(0, avg=1.2), self.route(1, avg=0.4)])
        self.assertEqual(best, 1)

    def test_time_is_last_tiebreaker(self):
        best, reason, _ = recommend.pick_best([self.route(0, hours=14), self.route(1, hours=11)])
        self.assertEqual(best, 1)
        self.assertIn("shortest travel time", reason)

    def test_no_travel_is_worse_than_severe(self):
        best, _, _ = recommend.pick_best([self.route(0, no_travel=5), self.route(1, severe=100)])
        self.assertEqual(best, 1)

    def test_warning_when_all_routes_blocked(self):
        _, _, warning = recommend.pick_best([self.route(0, no_travel=5), self.route(1, no_travel=9)])
        self.assertTrue(warning)


class AnalyzeEndpointTests(SimpleTestCase):
    def setUp(self):
        cache.clear()

    @staticmethod
    def fake_routes():
        def line(lon):
            return [(40.0 + i * 0.1, lon) for i in range(0, 21)]

        return [
            {"distance_m": 220000, "duration_s": 9000, "points": line(-100.0)},   # route 0: calm
            {"distance_m": 230000, "duration_s": 9500, "points": line(-101.0)},   # route 1: windy
            {"distance_m": 240000, "duration_s": 9900, "points": line(-102.0)},   # route 2: very windy
        ]

    @staticmethod
    def fake_get_series(points):
        out = []
        for lat, lon in points:
            wind = {-100.0: 10.0, -101.0: 40.0, -102.0: 60.0}[round(lon, 1)]
            out.append(fake_series(wind=wind))
        return out

    def post(self, load_lb):
        with patch("routing.services.tomtom.fetch_routes", return_value=self.fake_routes()), patch(
            "routing.services.weather.get_series", side_effect=self.fake_get_series
        ):
            return APIClient().post(
                "/api/analyze/",
                {
                    "origin": {"lat": 40.0, "lon": -100.0},
                    "destination": {"lat": 42.0, "lon": -100.0},
                    "departure": "2026-12-12T08:00:00Z",
                    "load_lb": load_lb,
                },
                format="json",
            )

    def test_calm_route_is_recommended(self):
        resp = self.post(45000)
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body["recommended_id"], 0)
        self.assertEqual(len(body["routes"]), 3)

    def test_load_weight_changes_risk(self):
        light = self.post(10000).json()["routes"][1]
        heavy = self.post(45000).json()["routes"][1]
        # 40 mph wind: High for a light load, Severe for a load over 40,000 lb
        self.assertEqual(light["worst_label"], "High")
        self.assertEqual(heavy["worst_label"], "Severe")

    def test_very_windy_route_is_no_travel(self):
        route2 = self.post(1000).json()["routes"][2]
        self.assertEqual(route2["worst_label"], "No Travel")
        self.assertGreater(route2["risk_miles"]["no_travel"], 0)

    def test_heatmap_has_49_hours(self):
        body = self.post(20000).json()
        self.assertEqual(body["heatmap"]["hours"], 49)
        self.assertEqual(len(body["heatmap"]["points"][0]["levels"]), 49)

    def test_bad_input(self):
        resp = APIClient().post("/api/analyze/", {"origin": "x"}, format="json")
        self.assertEqual(resp.status_code, 400)


# ---------------------------------------------------------------------------
# Place search tests
# ---------------------------------------------------------------------------
from routing.services import tomtom


class GeocodeSearchTests(SimpleTestCase):
    CITY = [{"label": "Denver, CO", "lat": 39.74, "lon": -104.99}]
    STREET = [{"label": "Denver Drive, La Mesa, CA", "lat": 32.7, "lon": -117.0}]

    def test_city_name_searches_cities_first(self):
        with patch("routing.services.tomtom._geocode_call", return_value=self.CITY) as call:
            result = tomtom.geocode("Denver")
        self.assertEqual(result, self.CITY)
        self.assertEqual(call.call_count, 1)
        self.assertEqual(call.call_args[0][2], "Municipality")

    def test_falls_back_to_addresses_when_no_city_found(self):
        def fake(query, limit, entity_types=None):
            return [] if entity_types else self.STREET

        with patch("routing.services.tomtom._geocode_call", side_effect=fake):
            self.assertEqual(tomtom.geocode("Denver Drive"), self.STREET)

    def test_text_with_a_number_searches_addresses(self):
        with patch("routing.services.tomtom._geocode_call", return_value=self.STREET) as call:
            tomtom.geocode("120 Denver Drive")
        self.assertEqual(call.call_count, 1)
        self.assertIsNone(call.call_args[0][2] if len(call.call_args[0]) > 2 else None)


class GeocodeRequestTests(SimpleTestCase):
    """Checks what we actually send to TomTom (the web call itself is simulated)."""

    @staticmethod
    def fake_response(results):
        class FakeResp:
            status_code = 200

            def json(self):
                return {"results": results}

        return FakeResp()

    def setUp(self):
        import os

        os.environ["TOMTOM_KEY"] = "test-key"

    def test_request_asks_for_cities_and_is_biased_to_the_usa(self):
        city = {"address": {"freeformAddress": "Denver, CO"}, "position": {"lat": 39.74, "lon": -104.99}}
        with patch("routing.services.tomtom.requests.get", return_value=self.fake_response([city])) as get:
            places = tomtom.geocode("Denver")
        params = get.call_args.kwargs["params"]
        self.assertEqual(places[0]["label"], "Denver, CO")
        self.assertEqual(params["entityTypeSet"], "Municipality")
        self.assertEqual(params["countrySet"], "US,CA")
        self.assertIn("lat", params)
        self.assertIn("lon", params)

    def test_duplicate_places_are_removed(self):
        a = {"address": {"freeformAddress": "Denver, CO"}, "position": {"lat": 39.74, "lon": -104.99}}
        with patch("routing.services.tomtom.requests.get", return_value=self.fake_response([a, a])):
            places = tomtom.geocode("Denver")
        self.assertEqual(len(places), 1)
