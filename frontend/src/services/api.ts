import axios from "axios";

export const API_BASE =
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

export const WS_BASE =
  import.meta.env.VITE_WS_URL || "ws://localhost:8000";

export const api = axios.create({
  baseURL: API_BASE,
  timeout: 15000,
  headers: {
    "Content-Type": "application/json",
  },
});

export const simulationApi = {
  state: () => api.get("/api/simulation/state"),

  scenarios: () => api.get("/api/simulation/scenarios"),

  start: () => api.post("/api/simulation/start"),

  pause: () => api.post("/api/simulation/pause"),

  reset: () => api.post("/api/simulation/reset"),

  runScenario: (scenarioName: string) =>
    api.post(
      `/api/simulation/scenario/${encodeURIComponent(scenarioName)}`,
    ),

  setSpeed: (speed: number) =>
    api.post("/api/simulation/speed", {
      speed,
    }),

  step: () => api.post("/api/simulation/step"),

  setMode: (mode: string) =>
    api.post("/api/simulation/mode", {
      mode,
    }),

  inject: (payload: unknown) =>
    api.post("/api/simulation/inject", payload),

  rag: (question: string) =>
    api.post("/api/rag/query", {
      question,
    }),
};