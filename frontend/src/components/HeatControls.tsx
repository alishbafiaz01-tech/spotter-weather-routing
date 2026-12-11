import { useEffect, useState } from "react";

interface Props {
  start: string;
  hours: number; // 49 (hour 0 to 48)
  hour: number;
  onHour: (h: number) => void;
  show: boolean;
  onShow: (v: boolean) => void;
}

export default function HeatControls({ start, hours, hour, onHour, show, onShow }: Props) {
  const [playing, setPlaying] = useState(false);

  useEffect(() => {
    if (!playing) return;
    const timer = setInterval(() => onHour((hour + 1) % hours), 500);
    return () => clearInterval(timer);
  }, [playing, hour, hours, onHour]);

  const when = new Date(new Date(start).getTime() + hour * 3600 * 1000);
  const label = when.toLocaleString([], { weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });

  return (
    <div className="heat-controls">
      <label className="heat-toggle">
        <input type="checkbox" checked={show} onChange={(e) => onShow(e.target.checked)} /> Weather heatmap
      </label>
      {show && (
        <>
          <button type="button" onClick={() => setPlaying((p) => !p)}>
            {playing ? "Pause" : "Play"}
          </button>
          <input
            type="range"
            min={0}
            max={hours - 1}
            value={hour}
            onChange={(e) => onHour(Number(e.target.value))}
          />
          <span className="heat-label">
            +{hour} h · {label}
          </span>
        </>
      )}
    </div>
  );
}
