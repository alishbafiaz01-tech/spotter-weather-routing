import type { RouteResult } from "../types";
import { LEVEL_COLORS, ROUTE_COLORS, ROUTE_NAMES } from "../risk";

interface Props {
  route: RouteResult;
  selected: boolean;
  recommended: boolean;
  onSelect: () => void;
}

function fmtTime(iso: string) {
  return new Date(iso).toLocaleString([], { weekday: "short", hour: "numeric", minute: "2-digit" });
}

export default function RouteCard({ route, selected, recommended, onSelect }: Props) {
  const m = route.risk_miles;
  const parts = [m.low, m.moderate, m.high, m.severe, m.no_travel];
  const total = parts.reduce((a, b) => a + b, 0) || 1;

  return (
    <div className={`route-card ${selected ? "selected" : ""}`} onClick={onSelect}>
      <div className="route-card-head">
        <span className="dot" style={{ background: ROUTE_COLORS[route.id % 3] }} />
        <strong>{ROUTE_NAMES[route.id] ?? `Route ${route.id + 1}`}</strong>
        {recommended && <span className="badge">Recommended</span>}
        <span className="worst" style={{ color: LEVEL_COLORS[route.worst_level] }}>
          Worst: {route.worst_label}
        </span>
      </div>

      <div className="route-stats">
        <span>{route.distance_miles.toLocaleString()} mi</span>
        <span>{route.duration_hours} h</span>
        <span>Arrive {fmtTime(route.arrival)}</span>
      </div>

      <div className="risk-bar" title="Miles at each risk level">
        {parts.map((p, i) =>
          p > 0 ? <div key={i} style={{ width: `${(p / total) * 100}%`, background: LEVEL_COLORS[i] }} /> : null
        )}
      </div>

      <div className="risk-miles">
        <span>Severe: {m.severe + m.no_travel > 0 ? `${m.severe} mi` : "0 mi"}</span>
        <span>High: {m.high} mi</span>
        <span>Avg risk: {route.avg_risk.toFixed(2)}</span>
        {m.no_travel > 0 && <span className="danger">No Travel: {m.no_travel} mi</span>}
      </div>
    </div>
  );
}
