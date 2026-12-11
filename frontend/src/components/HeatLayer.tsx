import { useMemo } from "react";
import { Circle, Pane } from "react-leaflet";
import type { HeatPoint } from "../types";
import { LEVEL_COLORS } from "../risk";

interface Props {
  points: HeatPoint[];
  hour: number;
  radiusMeters: number;
}

/**
 * Weather heatmap along the trip corridor.
 * Each corridor point is a soft colored zone (green = Low ... dark red = No Travel)
 * for the chosen hour. Zones are blurred together with CSS, so the color always shows
 * the risk level itself and does not get hotter just because zones overlap.
 */
export default function HeatLayer({ points, hour, radiusMeters }: Props) {
  // draw low risk first and high risk last so dangerous areas stay visible on top
  const zones = useMemo(() => {
    const list = points.map((p, i) => ({
      id: i,
      lat: p.lat,
      lon: p.lon,
      level: p.levels[Math.min(hour, p.levels.length - 1)],
    }));
    return list.sort((a, b) => a.level - b.level);
  }, [points, hour]);

  return (
    <Pane name="weather-heat" style={{ zIndex: 350, filter: "blur(14px)", opacity: 0.8, pointerEvents: "none" }}>
      {zones.map((z, i) => (
        <Circle
          key={i}
          center={[z.lat, z.lon]}
          radius={radiusMeters}
          pathOptions={{ stroke: false, fillColor: LEVEL_COLORS[z.level], fillOpacity: 0.75, interactive: false }}
        />
      ))}
    </Pane>
  );
}
