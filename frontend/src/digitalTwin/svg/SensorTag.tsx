export function SensorTag({ x, y, label, value, alert }: { x: number; y: number; label: string; value: string; alert?: boolean }) {
  return <g className={`sensor-tag ${alert ? "alert" : ""}`} transform={`translate(${x} ${y})`}><rect width="92" height="29" rx="7" /><text x="8" y="12">{label}</text><text x="84" y="20" textAnchor="end">{value}</text></g>;
}
