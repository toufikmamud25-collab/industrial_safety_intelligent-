import type { PlantState } from "../types";
import { GlassCard } from "../components/ui/GlassCard";
const names=["Sensor Intelligence","Equipment Health","Vision Intelligence","Permit Intelligence","Worker Safety","Shift Intelligence","Compliance","Incident Pattern","Risk Fusion","Emergency Orchestrator"];
export function AgentStatusPanel({ state }: { state: PlantState }) {
  return <GlassCard eyebrow="MULTI-AGENT RUNTIME" title="Agent Mesh"><div className="agent-list">{names.map(name => <article key={name}><i className="online" /><div><strong>{name}</strong><small>ACTIVE · CONFIDENCE 94%</small></div></article>)}</div></GlassCard>;
}
