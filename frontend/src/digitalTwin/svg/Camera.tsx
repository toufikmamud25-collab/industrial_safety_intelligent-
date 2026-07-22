export function Camera({ x, y, active = true }: { x: number; y: number; active?: boolean }) {
  return <g className={`camera ${active ? "active" : ""}`} transform={`translate(${x} ${y})`}><rect x="-12" y="-8" width="24" height="16" rx="3" /><circle cx="4" r="5" /><path d="M-12 5L-21 14" /></g>;
}
