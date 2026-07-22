export function EmergencyTruck({ x, y, active }: { x: number; y: number; active: boolean }) {
  if (!active) return null;
  return <g className="emergency-truck" transform={`translate(${x} ${y})`}><rect x="-38" y="-20" width="76" height="37" rx="7" /><rect x="8" y="-16" width="25" height="20" rx="3" /><circle cx="-22" cy="20" r="8" /><circle cx="24" cy="20" r="8" /><rect className="truck-light" x="-10" y="-27" width="20" height="7" rx="3" /><text textAnchor="middle" y="2">ERT</text></g>;
}
