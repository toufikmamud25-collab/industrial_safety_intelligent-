import { useEffect, useState } from "react";
import type { AxiosError } from "axios";

import { PageHeading } from "../components/layout/PageHeading";
import { GlassCard } from "../components/ui/GlassCard";
import { simulationApi } from "../services/api";
import { usePlant } from "../store/usePlant";

interface BackendScenario {
  id?: string;
  name?: string;
  scenario_name?: string;
  label?: string;
  description?: string;
}

interface CommandResult {
  status: "idle" | "loading" | "success" | "error";
  message: string;
}

const fallbackScenarios: BackendScenario[] = [
  {
    id: "gas_leak",
    name: "gas_leak",
    label: "Gas Leak",
    description: "Simulate a toxic gas release.",
  },
  {
    id: "fire",
    name: "fire",
    label: "Fire",
    description: "Simulate a fire in a process zone.",
  },
  {
    id: "pressure_spike",
    name: "pressure_spike",
    label: "Pressure Spike",
    description: "Increase process pressure beyond safe limits.",
  },
  {
    id: "equipment_failure",
    name: "equipment_failure",
    label: "Equipment Failure",
    description: "Simulate equipment degradation and failure.",
  },
  {
    id: "ppe_violation",
    name: "ppe_violation",
    label: "PPE Violation",
    description: "Simulate worker PPE non-compliance.",
  },
  {
    id: "permit_conflict",
    name: "permit_conflict",
    label: "Permit Conflict",
    description: "Simulate an unsafe permit conflict.",
  },
];

function getScenarioName(scenario: BackendScenario): string {
  return scenario.scenario_name || scenario.name || scenario.id || "";
}

function getScenarioLabel(scenario: BackendScenario): string {
  const raw =
    scenario.label ||
    scenario.name ||
    scenario.scenario_name ||
    scenario.id ||
    "Scenario";

  return raw.replaceAll("_", " ");
}

export function OperationsPage() {
  const state = usePlant((store) => store.state);

  const [scenarios, setScenarios] =
    useState<BackendScenario[]>(fallbackScenarios);

  const [commandResult, setCommandResult] = useState<CommandResult>({
    status: "idle",
    message: "Simulation control is ready.",
  });

  const [activeCommand, setActiveCommand] = useState<string | null>(null);

  useEffect(() => {
    const loadScenarios = async () => {
      try {
        const response = await simulationApi.scenarios();

        const responseData =
          response.data?.data ?? response.data?.scenarios ?? response.data;

        if (Array.isArray(responseData) && responseData.length > 0) {
          const normalized = responseData.map(
            (item: string | BackendScenario) => {
              if (typeof item === "string") {
                return {
                  id: item,
                  name: item,
                  label: item.replaceAll("_", " "),
                };
              }

              return item;
            },
          );

          setScenarios(normalized);
        }
      } catch (error) {
        console.error(
          "Could not load backend scenarios. Using fallback list.",
          error,
        );
      }
    };

    loadScenarios();
  }, []);

  const runCommand = async (
    commandName: string,
    request: () => Promise<unknown>,
  ) => {
    setActiveCommand(commandName);

    setCommandResult({
      status: "loading",
      message: `${commandName} is being executed...`,
    });

    try {
      await request();

      setCommandResult({
        status: "success",
        message: `${commandName} completed successfully.`,
      });
    } catch (unknownError) {
      const error = unknownError as AxiosError<{
        detail?: unknown;
        message?: string;
      }>;

      console.error(`${commandName} failed:`, error);

      let backendMessage = "Request failed.";

      const detail = error.response?.data?.detail;

      if (typeof detail === "string") {
        backendMessage = detail;
      } else if (Array.isArray(detail)) {
        backendMessage = detail
          .map((item: any) => {
            const location = Array.isArray(item.loc)
              ? item.loc.join(".")
              : "request";

            return `${location}: ${item.msg}`;
          })
          .join(" | ");
      } else if (error.response?.data?.message) {
        backendMessage = error.response.data.message;
      } else if (error.message) {
        backendMessage = error.message;
      }

      setCommandResult({
        status: "error",
        message: `${commandName} failed: ${backendMessage}`,
      });
    } finally {
      setActiveCommand(null);
    }
  };

  const runScenario = async (scenario: BackendScenario) => {
    const scenarioName = getScenarioName(scenario);

    if (!scenarioName) {
      setCommandResult({
        status: "error",
        message: "This scenario does not contain a valid scenario name.",
      });

      return;
    }

    await runCommand(`Scenario: ${getScenarioLabel(scenario)}`, () =>
      simulationApi.runScenario(scenarioName),
    );
  };

  const loading = commandResult.status === "loading";

  return (
    <div className="standard-page">
      <PageHeading
        eyebrow="SIMULATION CONTROL"
        title="Operations"
        description="Run scenarios and inject compound hazards for the hackathon demonstration."
      />

      <div className="operation-buttons">
        <button
          type="button"
          disabled={loading}
          onClick={() => runCommand("Start simulation", simulationApi.start)}
        >
          {activeCommand === "Start simulation" ? "STARTING..." : "START"}
        </button>

        <button
          type="button"
          disabled={loading}
          onClick={() => runCommand("Pause simulation", simulationApi.pause)}
        >
          {activeCommand === "Pause simulation" ? "PAUSING..." : "PAUSE"}
        </button>

        <button
          type="button"
          disabled={loading}
          onClick={() => runCommand("Reset simulation", simulationApi.reset)}
        >
          {activeCommand === "Reset simulation" ? "RESETTING..." : "RESET"}
        </button>

        <button
          type="button"
          disabled={loading}
          onClick={() =>
            runCommand("Advance one simulation step", simulationApi.step)
          }
        >
          STEP
        </button>
      </div>

      <section className={`operation-result ${commandResult.status}`}>
        <span>COMMAND STATUS</span>
        <strong>{commandResult.message}</strong>
      </section>

      <GlassCard
        eyebrow="HAZARD INJECTION"
        title="Scenario Triggers"
        value={`${scenarios.length} AVAILABLE`}
      >
        <div className="scenario-trigger-grid">
          {scenarios.map((scenario) => {
            const name = getScenarioName(scenario);
            const label = getScenarioLabel(scenario);

            return (
              <button
                type="button"
                key={name}
                className="scenario-trigger"
                disabled={loading}
                onClick={() => runScenario(scenario)}
              >
                <strong>{label}</strong>

                <span>
                  {scenario.description ||
                    `Run the ${label} simulation scenario.`}
                </span>

                <small>POST /api/simulation/scenario/{name}</small>
              </button>
            );
          })}
        </div>
      </GlassCard>

      <GlassCard eyebrow="CURRENT SIMULATION" title="Runtime State">
        <div className="detail-grid">
          <div>
            <span>RUNNING</span>
            <strong>{state?.running ? "YES" : "NO"}</strong>
          </div>

          <div>
            <span>STAGE</span>
            <strong>{state?.stage ?? "UNKNOWN"}</strong>
          </div>

          <div>
            <span>SPEED</span>
            <strong>{state?.speed ?? 1}×</strong>
          </div>

          <div>
            <span>AUTO RESPONSE</span>
            <strong>{state?.auto_response ? "ENABLED" : "DISABLED"}</strong>
          </div>

          <div>
            <span>PLANT RISK</span>
            <strong>{Math.round(state?.plant_risk ?? 0)}</strong>
          </div>

          <div>
            <span>SEVERITY</span>
            <strong className={state?.severity?.toLowerCase()}>
              {state?.severity ?? "UNKNOWN"}
            </strong>
          </div>

          <div>
            <span>ACTIVE INCIDENT</span>
            <strong>{state?.active_incident_id ?? "NONE"}</strong>
          </div>

          <div>
            <span>SCENARIO</span>
            <strong>
              {state?.scenario?.replaceAll("_", " ") ?? "UNKNOWN"}
            </strong>
          </div>
        </div>
      </GlassCard>
    </div>
  );
}
