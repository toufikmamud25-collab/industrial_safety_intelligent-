import type { Equipment } from "../types";
import { GlassCard } from "../components/ui/GlassCard";
export function EquipmentHealthPanel({ equipment }: { equipment: Equipment[] }) {
  return <GlassCard eyebrow="PREDICTIVE MAINTENANCE" title="Equipment Health" value={equipment.length}><div className="matrix-list">{[...equipment].sort((a,b)=>a.health-b.health).slice(0,8).map(e => <article key={e.id}><div><strong>{e.name}</strong><small>{e.zone_id} · {e.operating_state}</small></div><span className={e.health<60?"alert":""}>{Math.round(e.health)}%</span></article>)}</div></GlassCard>;
}
