export function ControlRoom({ x, y }: { x: number; y: number }) {
  return <g className="control-room" transform={`translate(${x} ${y})`}>
    <rect width="200" height="120" rx="10" className="building-shell" />
    <rect x="16" y="20" width="48" height="32" rx="4" className="window" />
    <rect x="76" y="20" width="48" height="32" rx="4" className="window" />
    <rect x="136" y="20" width="48" height="32" rx="4" className="window" />
    <rect x="75" y="69" width="50" height="51" className="door" />
    <path d="M0 62H200" className="building-line" />
    <text x="100" y="145" textAnchor="middle" className="machine-caption">CONTROL ROOM</text>
  </g>;
}
