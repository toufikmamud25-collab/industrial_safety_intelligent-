import type { Worker } from "../types";
import { GlassCard } from "../components/ui/GlassCard";
export function WorkerAccountingPanel({ workers }: { workers: Worker[] }) {
  const exposed = workers.filter(w => w.exposed).length, evacuating = workers.filter(w => w.evacuation_status === "EVACUATING").length, safe = workers.filter(w => w.evacuation_status === "SAFE").length;
  return <GlassCard eyebrow="PERSONNEL SAFETY" title="Worker Accounting"><div className="triple-stats"><article><span>EXPOSED</span><strong className={exposed ? "danger-text" : ""}>{exposed}</strong></article><article><span>EVACUATING</span><strong>{evacuating}</strong></article><article><span>SAFE</span><strong className="safe-text">{safe}</strong></article></div></GlassCard>;
}
