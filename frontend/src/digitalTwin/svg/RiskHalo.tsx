export function RiskHalo({ x, y, risk }: { x: number; y: number; risk: number }) {
  if (risk < 45) return null;
  return <g className={`risk-halo ${risk >= 75 ? "critical" : ""}`} transform={`translate(${x} ${y})`}><circle r={45 + risk * .25} /><circle r={30 + risk * .2} /></g>;
}
