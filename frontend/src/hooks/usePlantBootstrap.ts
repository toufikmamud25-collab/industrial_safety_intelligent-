import { useEffect } from "react";

import { simulationApi } from "../services/api";
import { PlantSocket } from "../services/ws";
import { usePlant } from "../store/usePlant";

import type { EventEnvelope, PlantState } from "../types";

function extractPlantState(responseData: unknown): PlantState {
  const response = responseData as any;

  const plantState =
    response?.data?.state ??
    response?.state ??
    response?.data ??
    response;

  if (
    !plantState ||
    typeof plantState !== "object" ||
    !plantState.plant_id
  ) {
    throw new Error("Invalid plant-state response");
  }

  return plantState as PlantState;
}

export function usePlantBootstrap() {
  const setState = usePlant((store) => store.setState);
  const applyEvent = usePlant((store) => store.applyEvent);
  const setConnected = usePlant((store) => store.setConnected);
  const setError = usePlant((store) => store.setError);

  useEffect(() => {
    let active = true;
    let pollTimer: number | undefined;
    let requestRunning = false;

    const load = async () => {
      if (!active || requestRunning) {
        return;
      }

      requestRunning = true;

      try {
        const response = await simulationApi.state();
        const plantState = extractPlantState(response.data);

        if (active) {
          setState(plantState);
          setError(undefined);
        }
      } catch (error) {
        console.error("Failed to load simulation state:", error);

        if (active) {
          setError("Backend state endpoint is unavailable.");
        }
      } finally {
        requestRunning = false;
      }
    };

    void load();

    // Faster refresh for the hackathon demonstration.
    pollTimer = window.setInterval(() => {
      void load();
    }, 1000);

    const socket = new PlantSocket(
      "PLANT-001",

      (data) => {
        if (!active) {
          return;
        }

        try {
          applyEvent(data as EventEnvelope);
        } catch (error) {
          console.error("Failed to apply WebSocket event:", error);
        }
      },

      (connected, endpoint) => {
        if (!active) {
          return;
        }

        setConnected(connected, endpoint);
      },
    );

    socket.start();

    return () => {
      active = false;

      if (pollTimer !== undefined) {
        window.clearInterval(pollTimer);
      }

      socket.stop();
    };
  }, [
    applyEvent,
    setConnected,
    setError,
    setState,
  ]);
}