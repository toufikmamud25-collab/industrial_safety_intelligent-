export function TankFarm({ x, y, count = 3 }: { x: number; y: number; count?: number }) {
  return <g className="tank-farm" transform={`translate(${x} ${y})`}>
    {Array.from({ length: count }).map((_, i) => <g key={i} transform={`translate(${i * 62} 0)`}>
      <ellipse cx="30" cy="22" rx="27" ry="12" className="tank-top" />
      <rect x="3" y="22" width="54" height="84" className="tank-body" />
      <ellipse cx="30" cy="106" rx="27" ry="12" className="tank-bottom" />
      <path d="M12 118V132M48 118V132" className="steel-line" />
      <text x="30" y="72" textAnchor="middle" className="tank-id">T-{i + 1}</text>
    </g>)}
    <text x="92" y="158" textAnchor="middle" className="machine-caption">TANK FARM</text>
  </g>;
}
