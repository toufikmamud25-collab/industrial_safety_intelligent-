import { create } from "zustand";
import type { EventEnvelope, PlantState } from "../types";

interface Store {
  state: PlantState | null;
  connected: boolean;
  socketEndpoint?: string;
  lastError?: string;
  setState: (state: PlantState) => void;
  setConnected: (value: boolean, endpoint?: string) => void;
  setError: (message?: string) => void;
  applyEvent: (event: EventEnvelope) => void;
}

const mergeById = <T extends object>(
  record: Record<string, T>,
  payload: any,
): Record<string, T> => {
  const item =
    payload?.sensor ??
    payload?.equipment ??
    payload?.worker ??
    payload?.zone ??
    payload?.permit ??
    payload?.vision ??
    payload;

  const id = item?.id ?? item?.camera_id;
  if (!id) return record;

  return {
    ...record,
    [id]: {
      ...(record[id] ?? {}),
      ...item,
    },
  };
};

const mergeArrayById = <T extends object>(
  record: Record<string, T>,
  items: any[],
): Record<string, T> =>
  items.reduce(
    (result, item) => mergeById(result, item),
    record,
  );

export const usePlant = create<Store>((set) => ({
  state: null,
  connected: false,

  setState: (state) => set({ state }),

  setConnected: (connected, socketEndpoint) =>
    set({ connected, socketEndpoint }),

  setError: (lastError) => set({ lastError }),

  applyEvent: (event) =>
    set((store) => {
      const payload: any = event.payload ?? {};

      // Full snapshots must replace the old state. Never merge
      // a reset snapshot into emergency-era state.
      if (
        event.event_type === "state_snapshot" ||
        event.event_type === "simulation_state"
      ) {
        return {
          ...store,
          state: payload.data ?? payload,
        };
      }

      if (payload.state) {
        return {
          ...store,
          state: payload.state,
        };
      }

      if (!store.state) return store;

      const state: PlantState = {
        ...store.state,
        sensors: { ...store.state.sensors },
        equipment: { ...store.state.equipment },
        workers: { ...store.state.workers },
        zones: { ...store.state.zones },
        permits: { ...store.state.permits },
        vision: { ...store.state.vision },
        emergency: { ...store.state.emergency },
        timeline: [...store.state.timeline],
        agent_decisions: [...store.state.agent_decisions],
      };

      switch (event.event_type) {
        case "sensor_update":
          state.sensors = mergeById(state.sensors, payload);
          break;

        case "equipment_update":
          state.equipment = mergeById(state.equipment, payload);
          break;

        case "worker_update":
        case "worker_location_update":
        case "evacuation_update":
          if (Array.isArray(payload.workers)) {
            state.workers = mergeArrayById(
              state.workers,
              payload.workers,
            );
          } else {
            state.workers = mergeById(state.workers, payload);
          }
          break;

        case "zone_update":
        case "zone_risk_update":
          if (Array.isArray(payload.zones)) {
            state.zones = mergeArrayById(
              state.zones,
              payload.zones,
            );
          } else {
            state.zones = mergeById(state.zones, payload);
          }

          if (typeof payload.plant_risk === "number") {
            state.plant_risk = payload.plant_risk;
          }
          break;

        case "permit_update":
          state.permits = mergeById(state.permits, payload);
          break;

        case "vision_update":
          state.vision = mergeById(state.vision, payload);
          break;

        case "emergency_triggered":
          state.emergency = {
            ...state.emergency,
            ...(payload.emergency ?? payload),
          };
          state.active_incident_id =
            payload.incident_id ??
            payload.active_incident_id ??
            state.active_incident_id;
          state.stage = payload.stage ?? state.stage;
          break;

        case "emergency_update":
        case "emergency_response_update": {
          state.emergency = {
            ...state.emergency,
            ...payload,
          };

          // Critical fix:
          // incident_id may contain the historical incident ID even
          // after resolution. active_incident_id is the authoritative
          // live value and is allowed to be null.
          if (
            Object.prototype.hasOwnProperty.call(
              payload,
              "active_incident_id",
            )
          ) {
            state.active_incident_id =
              payload.active_incident_id;
          } else if (
            !payload.resolved &&
            payload.incident_id
          ) {
            state.active_incident_id =
              payload.incident_id;
          }

          if (payload.resolved === true) {
            state.active_incident_id = null;
            state.stage = "NORMAL";
            state.severity = "NORMAL";

            state.emergency = {
              ...state.emergency,
              acknowledged: false,
              permit_suspended: false,
              equipment_isolated: false,
              evacuation_started: false,
              workers_exposed: 0,
              workers_evacuated: 0,
              missing_workers: 0,
              worker_accounting_confirmed: false,
              mitigation_started: false,
              fire_suppression_active: false,
              ventilation_active: false,
              gas_supply_isolated: false,
              recovery_progress: 0,
              response_state: "STANDBY",
              team_status: "STANDBY",
              incident_type: undefined,
              affected_zone: undefined,
              affected_zones: [],
              actions: [],
              automatic_actions: [],
            };
          }

          if (payload.stage) state.stage = payload.stage;
          if (payload.severity) state.severity = payload.severity;
          if (typeof payload.plant_risk === "number") {
            state.plant_risk = payload.plant_risk;
          }
          break;
        }

        case "timeline_event":
        case "incident_timeline_update":
          state.timeline = [
            ...state.timeline,
            payload,
          ].slice(-400);
          break;

        case "agent_decision":
          state.agent_decisions = [
            ...state.agent_decisions,
            payload,
          ].slice(-250);
          break;

        case "risk_update":
        case "compound_risk_detected":
          state.plant_risk =
            payload.plant_risk ??
            payload.final_score ??
            state.plant_risk;

          state.severity =
            payload.severity ??
            state.severity;

          if (payload.assessment) {
            state.agent_decisions = [
              ...state.agent_decisions,
              payload.assessment,
            ].slice(-250);
          }
          break;

        default:
          if (typeof payload.tick === "number") {
            state.tick = payload.tick;
          }
          if (typeof payload.plant_risk === "number") {
            state.plant_risk = payload.plant_risk;
          }
          if (payload.severity) {
            state.severity = payload.severity;
          }
      }

      return {
        ...store,
        state,
      };
    }),
}));
