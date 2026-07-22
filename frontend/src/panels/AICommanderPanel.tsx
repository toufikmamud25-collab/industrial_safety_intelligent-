import type { PlantState } from "../types";
import { GlassCard } from "../components/ui/GlassCard";
export function AICommanderPanel({ state }: { state: PlantState }) {
  const latest = state.agent_decisions.at(-1);
  const text = latest?.reasons?.[0] ?? latest?.triggering_conditions?.[0] ?? (state.active_incident_id ? "Executing isolation, evacuation, and mitigation plan." : "No immediate intervention is required.");
  return <GlassCard eyebrow="AI INCIDENT COMMANDER" title="Decision Summary" className="ai-panel"><p>{text}</p><div className="confidence-row"><span>CONFIDENCE</span><strong>{Math.round((latest?.confidence ?? .95) * 100)}%</strong></div></GlassCard>;
}
