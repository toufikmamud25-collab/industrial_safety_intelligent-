import type { TimelineEvent } from "../types";
import { GlassCard } from "../components/ui/GlassCard";
import { EmptyState } from "../components/ui/EmptyState";
export function TimelinePanel({ events }: { events: TimelineEvent[] }) {
  return <GlassCard eyebrow="LIVE EVENT BUS" title="Incident Timeline" value={events.length}><div className="timeline-list">{events.length === 0 && <EmptyState text="No events received." />}{events.slice(-10).reverse().map(e => <article key={`${e.tick}-${e.timestamp}`}><time>T+{e.simulation_time}s</time><i className={e.severity.toLowerCase()} /><div><strong>{e.event_type.replaceAll("_"," ")}</strong><p>{e.message}</p></div></article>)}</div></GlassCard>;
}
