export function Warehouse({ x, y }: { x: number; y: number }) {
  return <g className="warehouse" transform={`translate(${x} ${y})`}>
    <path d="M0 42L85 0L170 42V128H0Z" className="building-shell" />
    <rect x="55" y="70" width="60" height="58" className="warehouse-door" />
    <path d="M55 85H115M55 100H115M55 115H115" className="building-line" />
    <text x="85" y="151" textAnchor="middle" className="machine-caption">WAREHOUSE</text>
  </g>;
}
