import axios from "axios";
import type { AnalyzeResponse, Place } from "./types";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "";

function messageFrom(err: unknown): string {
  if (axios.isAxiosError(err)) {
    const serverMessage = err.response?.data?.error;
    if (serverMessage) return serverMessage;
    if (err.code === "ECONNABORTED") return "The request took too long. Please try again.";
    if (!err.response) return "Cannot reach the server. Is the backend running?";
  }
  return "Something went wrong. Please try again.";
}

export async function geocode(query: string): Promise<Place[]> {
  try {
    const res = await axios.get(`${API_BASE}/api/geocode/`, { params: { q: query } });
    return res.data.places as Place[];
  } catch (err) {
    throw new Error(messageFrom(err));
  }
}

export interface AnalyzePayload {
  origin: Place;
  destination: Place;
  departure: string; // ISO text in UTC
  load_lb: number;
}

export async function analyze(payload: AnalyzePayload): Promise<AnalyzeResponse> {
  try {
    const res = await axios.post(
      `${API_BASE}/api/analyze/`,
      {
        origin: { lat: payload.origin.lat, lon: payload.origin.lon },
        destination: { lat: payload.destination.lat, lon: payload.destination.lon },
        departure: payload.departure,
        load_lb: payload.load_lb,
      },
      { timeout: 120000 }
    );
    return res.data as AnalyzeResponse;
  } catch (err) {
    throw new Error(messageFrom(err));
  }
}
