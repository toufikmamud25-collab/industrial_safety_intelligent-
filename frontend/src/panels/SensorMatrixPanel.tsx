import type { Sensor } from "../types";
import { GlassCard } from "../components/ui/GlassCard";
export function SensorMatrixPanel({ sensors }: { sensors: Sensor[] }) {
  return <GlassCard eyebrow="PROCESS TELEMETRY" title="Sensor Matrix" value={sensors.length}><div className="matrix-list">{[...sensors].sort((a,b)=>b.anomaly_score-a.anomaly_score).slice(0,8).map(s => <article key={s.id}><div><strong>{s.sensor_type}</strong><small>{s.zone_id}</small></div><span className={s.anomaly_score>.65?"alert":""}>{s.value.toFixed(1)} {s.unit}</span></article>)}</div></GlassCard>;
}
