import type { Permit } from "../types";
import { GlassCard } from "../components/ui/GlassCard";
export function PermitPanel({ permits }: { permits: Permit[] }) {
  return <GlassCard eyebrow="WORK CONTROL" title="Permit Status" value={permits.length}><div className="matrix-list">{permits.slice(0,8).map(p => <article key={p.id}><div><strong>{p.permit_type}</strong><small>{p.zone_id}</small></div><span className={!p.valid || p.status!=="ACTIVE"?"alert":""}>{p.status}</span></article>)}</div></GlassCard>;
}
