import type { PlantState } from "../types";
import { GlassCard } from "../components/ui/GlassCard";
import { SeverityBadge } from "../components/ui/SeverityBadge";
export function IncidentCommandPanel({ state }: { state: PlantState }) {
  const e = state.emergency;
  return <GlassCard eyebrow="INCIDENT COMMAND" title={state.active_incident_id ?? "NO ACTIVE INCIDENT"} value={<SeverityBadge severity={state.severity} />}>
    <div className="detail-grid"><div><span>TYPE</span><strong>{e.incident_type ?? "MONITORING"}</strong></div><div><span>ZONE</span><strong>{e.affected_zone ?? "NONE"}</strong></div><div><span>RESPONSE</span><strong>{e.response_state ?? "STANDBY"}</strong></div><div><span>TEAM</span><strong>{e.team_status ?? "READY"}</strong></div></div>
  </GlassCard>;
}
