import type { RouteResult } from "../types";
import { LEVEL_COLORS } from "../risk";

function fmt(iso: string) {
  return new Date(iso).toLocaleString([], { weekday: "short", hour: "numeric", minute: "2-digit" });
}

export default function CheckpointTable({ route }: { route: RouteResult }) {
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Mile</th>
            <th>ETA</th>
            <th>Wind</th>
            <th>Rain</th>
            <th>Snow</th>
            <th>Risk</th>
          </tr>
        </thead>
        <tbody>
          {route.checkpoints.map((c) => (
            <tr key={c.index} title={c.load_rule || undefined}>
              <td>{c.mile}</td>
              <td>{fmt(c.eta)}</td>
              <td>{c.wind_mph} mph</td>
              <td>{c.rain_in_hr} in/h</td>
              <td>{c.snow_in_hr} in/h</td>
              <td style={{ color: LEVEL_COLORS[c.level], fontWeight: 600 }}>
                {c.label}
                {c.load_rule ? " *" : ""}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="hint">* risk raised by the load weight rule (hover the row to read it)</p>
    </div>
  );
}
