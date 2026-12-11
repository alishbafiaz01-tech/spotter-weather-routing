import { LEVEL_COLORS, LEVEL_NAMES } from "../risk";

export default function Legend() {
  return (
    <div className="legend">
      <strong>Weather risk</strong>
      {LEVEL_NAMES.map((name, i) => (
        <div key={name} className="legend-row">
          <span className="legend-dot" style={{ background: LEVEL_COLORS[i] }} />
          {name}
        </div>
      ))}
    </div>
  );
}
