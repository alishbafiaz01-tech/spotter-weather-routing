import { useEffect, useMemo } from "react";
import L from "leaflet";
import { CircleMarker, MapContainer, Polyline, Popup, TileLayer, Tooltip, useMap } from "react-leaflet";
import type { AnalyzeResponse, Place } from "../types";
import { LEVEL_COLORS, ROUTE_COLORS, ROUTE_NAMES } from "../risk";
import HeatLayer from "./HeatLayer";

interface Props {
  result: AnalyzeResponse | null;
  origin: Place | null;
  destination: Place | null;
  selectedId: number;
  onSelect: (id: number) => void;
  showHeat: boolean;
  hour: number;
}

function FitToRoutes({ result }: { result: AnalyzeResponse | null }) {
  const map = useMap();
  useEffect(() => {
    if (!result) return;
    const all = result.routes.flatMap((r) => r.geometry);
    if (!all.length) return;
    const bounds = L.latLngBounds(all as [number, number][]);
    // wait a moment so the map has its final size, then zoom to the routes
    const timer = setTimeout(() => {
      map.invalidateSize();
      map.fitBounds(bounds, { padding: [50, 50], animate: false });
    }, 60);
    return () => clearTimeout(timer);
  }, [result, map]);
  return null;
}

function fmt(iso: string) {
  return new Date(iso).toLocaleString([], { weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
}

export default function MapView({ result, origin, destination, selectedId, onSelect, showHeat, hour }: Props) {
  // draw the selected route last so it sits on top
  const ordered = useMemo(() => {
    if (!result) return [];
    return [...result.routes].sort((a, b) => Number(a.id === selectedId) - Number(b.id === selectedId));
  }, [result, selectedId]);

  // zone size follows the checkpoint spacing so the corridor looks continuous
  const heatRadius = useMemo(() => {
    if (!result) return 20000;
    const spacing = Math.max(...result.routes.map((r) => r.interval_miles));
    return spacing * 1609 * 0.65;
  }, [result]);

  return (
    <MapContainer center={[39.5, -98.35]} zoom={4} preferCanvas style={{ height: "100%", width: "100%" }}>
      <TileLayer attribution="&copy; OpenStreetMap contributors" url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />
      <FitToRoutes result={result} />

      {result && showHeat && (
        <HeatLayer points={result.heatmap.points} hour={hour} radiusMeters={heatRadius} />
      )}

      {ordered.map((r) => {
        const selected = r.id === selectedId;
        return (
          <Polyline
            key={`line-${r.id}`}
            positions={r.geometry}
            pathOptions={{ color: ROUTE_COLORS[r.id % 3], weight: selected ? 7 : 4, opacity: selected ? 0.95 : 0.5 }}
            eventHandlers={{ click: () => onSelect(r.id) }}
          />
        );
      })}

      {ordered.map((r) => {
        const selected = r.id === selectedId;
        return r.checkpoints.map((c) => (
          <CircleMarker
            key={`cp-${r.id}-${c.index}`}
            center={[c.lat, c.lon]}
            radius={selected ? 7 : 3}
            pathOptions={{ color: "#ffffff", weight: selected ? 2 : 1, fillColor: LEVEL_COLORS[c.level], fillOpacity: 1 }}
            eventHandlers={{ click: () => onSelect(r.id) }}
          >
            {selected && (
              <Popup>
                <strong>
                  {ROUTE_NAMES[r.id]} · mile {c.mile}
                </strong>
                <br />
                ETA: {fmt(c.eta)}
                <br />
                Wind {c.wind_mph} mph · Rain {c.rain_in_hr} in/h · Snow {c.snow_in_hr} in/h
                <br />
                <span style={{ color: LEVEL_COLORS[c.level], fontWeight: 700 }}>{c.label}</span>
                {c.load_rule && (
                  <>
                    <br />
                    <em>{c.load_rule}</em>
                  </>
                )}
                {c.forecast_clamped && (
                  <>
                    <br />
                    <em>Beyond forecast range: nearest available hour used</em>
                  </>
                )}
              </Popup>
            )}
          </CircleMarker>
        ));
      })}

      {origin && (
        <CircleMarker center={[origin.lat, origin.lon]} radius={9} pathOptions={{ color: "#fff", weight: 3, fillColor: "#111827", fillOpacity: 1 }}>
          <Tooltip permanent direction="top">Start</Tooltip>
        </CircleMarker>
      )}
      {destination && (
        <CircleMarker center={[destination.lat, destination.lon]} radius={9} pathOptions={{ color: "#fff", weight: 3, fillColor: "#111827", fillOpacity: 1 }}>
          <Tooltip permanent direction="top">End</Tooltip>
        </CircleMarker>
      )}
    </MapContainer>
  );
}
