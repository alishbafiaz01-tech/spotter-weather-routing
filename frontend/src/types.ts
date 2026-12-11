export interface Place {
  label: string;
  lat: number;
  lon: number;
}

export interface Checkpoint {
  index: number;
  mile: number;
  lat: number;
  lon: number;
  eta: string;
  segment_miles: number;
  wind_mph: number;
  rain_in_hr: number;
  snow_in_hr: number;
  forecast_clamped: boolean;
  level: number;
  label: string;
  load_rule: string;
}

export interface RiskMiles {
  low: number;
  moderate: number;
  high: number;
  severe: number;
  no_travel: number;
}

export interface RouteResult {
  id: number;
  distance_miles: number;
  duration_hours: number;
  arrival: string;
  interval_miles: number;
  geometry: [number, number][];
  checkpoints: Checkpoint[];
  risk_miles: RiskMiles;
  avg_risk: number;
  worst_level: number;
  worst_label: string;
}

export interface HeatPoint {
  lat: number;
  lon: number;
  levels: number[];
}

export interface AnalyzeResponse {
  departure: string;
  load_lb: number;
  routes: RouteResult[];
  recommended_id: number;
  recommendation_reason: string;
  warning: string;
  heatmap: { start: string; hours: number; points: HeatPoint[] };
}
