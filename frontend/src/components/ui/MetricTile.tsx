import type { ReactNode } from "react";
export function MetricTile({ label, value, note, icon }: {
  label: string; value: ReactNode; note?: string; icon?: ReactNode;
}) {
  return <article className="metric-tile glass-card">{icon && <i className="metric-icon">{icon}</i>}<span>{label}</span><strong>{value}</strong>{note && <small>{note}</small>}</article>;
}
