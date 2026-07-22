export function ProgressBar({ value, label }: { value: number; label?: string }) {
  const safe = Math.max(0, Math.min(100, Number(value) || 0));
  return <div className="progress-wrap">{label && <div className="progress-label"><span>{label}</span><strong>{Math.round(safe)}%</strong></div>}<div className="progress-track"><i style={{ width: `${safe}%` }} /></div></div>;
}
