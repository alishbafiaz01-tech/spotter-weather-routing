import { useState } from "react";
import { analyze } from "./api";
import type { AnalyzeResponse, Place } from "./types";
import PlaceInput from "./components/PlaceInput";
import RouteCard from "./components/RouteCard";
import CheckpointTable from "./components/CheckpointTable";
import MapView from "./components/MapView";
import HeatControls from "./components/HeatControls";
import Legend from "./components/Legend";
import { ROUTE_NAMES } from "./risk";

function defaultDeparture(): string {
  // next full hour, in the format the datetime input wants (local time)
  const d = new Date(Date.now() + 3600 * 1000);
  d.setMinutes(0, 0, 0);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:00`;
}

export default function App() {
  const [origin, setOrigin] = useState<Place | null>(null);
  const [destination, setDestination] = useState<Place | null>(null);
  const [departure, setDeparture] = useState(defaultDeparture());
  const [load, setLoad] = useState("40000");

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<AnalyzeResponse | null>(null);
  const [selectedId, setSelectedId] = useState(0);

  const [showHeat, setShowHeat] = useState(true);
  const [hour, setHour] = useState(0);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    if (!origin || !destination) {
      setError("Please choose the origin and destination from the suggestions list.");
      return;
    }
    const loadNumber = Number(load);
    if (!Number.isFinite(loadNumber) || loadNumber < 0) {
      setError("Load weight must be a number (pounds).");
      return;
    }
    setLoading(true);
    try {
      const data = await analyze({
        origin,
        destination,
        departure: new Date(departure).toISOString(),
        load_lb: loadNumber,
      });
      setResult(data);
      setSelectedId(data.recommended_id);
      setHour(0);
    } catch (err) {
      setResult(null);
      setError((err as Error).message);
    } finally {
      setLoading(false);
    }
  }

  const selected = result?.routes.find((r) => r.id === selectedId) ?? null;
  const beyondForecast = !!result?.routes.some((r) => r.checkpoints.some((c) => c.forecast_clamped));

  return (
    <div className="app">
      <aside className="sidebar">
        <h2>Weather-Aware Truck Routing</h2>

        <form onSubmit={submit}>
          <PlaceInput label="Origin" value={origin} onChange={setOrigin} />
          <PlaceInput label="Destination" value={destination} onChange={setDestination} />
          <div className="row">
            <div className="field">
              <label>Departure</label>
              <input type="datetime-local" value={departure} onChange={(e) => setDeparture(e.target.value)} required />
            </div>
            <div className="field">
              <label>Load (lb)</label>
              <input type="number" min={0} step={500} value={load} onChange={(e) => setLoad(e.target.value)} required />
            </div>
          </div>
          <button className="primary" type="submit" disabled={loading}>
            {loading ? "Analyzing routes and weather..." : "Find safest route"}
          </button>
        </form>

        {error && <div className="error-box">{error}</div>}

        {result && (
          <>
            <div className="reco">
              <strong>Recommended: {ROUTE_NAMES[result.recommended_id]}</strong>
              <p>{result.recommendation_reason}</p>
              {result.warning && <p className="danger">{result.warning}</p>}
            </div>

            {beyondForecast && (
              <div className="notice">
                Some arrival times are outside the 7-day forecast, so the nearest available forecast hour was used there.
              </div>
            )}

            {result.routes.map((r) => (
              <RouteCard
                key={r.id}
                route={r}
                selected={r.id === selectedId}
                recommended={r.id === result.recommended_id}
                onSelect={() => setSelectedId(r.id)}
              />
            ))}

            {selected && (
              <>
                <h3>
                  {ROUTE_NAMES[selected.id]} checkpoints (every {selected.interval_miles} mi)
                </h3>
                <CheckpointTable route={selected} />
              </>
            )}
          </>
        )}
      </aside>

      <main className="map-area">
        <MapView
          result={result}
          origin={origin}
          destination={destination}
          selectedId={selectedId}
          onSelect={setSelectedId}
          showHeat={showHeat}
          hour={hour}
        />
        <Legend />
        {result && (
          <HeatControls
            start={result.heatmap.start}
            hours={result.heatmap.hours}
            hour={hour}
            onHour={setHour}
            show={showHeat}
            onShow={setShowHeat}
          />
        )}
      </main>
    </div>
  );
}
