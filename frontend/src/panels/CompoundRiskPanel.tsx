import type { PlantState } from "../types";
import { GlassCard } from "../components/ui/GlassCard";
export function CompoundRiskPanel({ state }: { state: PlantState }) {
  const latest = state.agent_decisions.at(-1); const rules = latest?.rules_triggered ?? latest?.triggering_conditions ?? [];
  return <GlassCard eyebrow="RISK FUSION" title="Compound Hazards" value={Math.round(latest?.compound_bonus ?? 0)}><div className="risk-tags">{rules.length === 0 && <span className="muted-tag">No compound rule active</span>}{rules.slice(0,6).map(r => <span key={r}>{r}</span>)}</div></GlassCard>;
}
