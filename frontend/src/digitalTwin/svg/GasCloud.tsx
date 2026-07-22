export function GasCloud({ x, y, radius }: { x: number; y: number; radius: number }) {
  if (radius <= 0.05) return null;
  const r = 28 + radius * 12;
  return <g className="gas-cloud" transform={`translate(${x} ${y})`}><ellipse rx={r} ry={r * .48} /><ellipse className="gas-secondary" cx={r * .35} cy={-r * .15} rx={r * .62} ry={r * .34} /><text textAnchor="middle" y="4">TOXIC GAS</text></g>;
}
