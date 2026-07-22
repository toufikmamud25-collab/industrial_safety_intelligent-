export function StatusDot({ active, label }: { active: boolean; label?: string }) {
  return <span className={`status-dot ${active ? "active" : "inactive"}`} title={label} />;
}
