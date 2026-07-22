export function AlarmBeacon({ x, y, active }: { x: number; y: number; active: boolean }) {
  return <g className={`alarm-beacon ${active ? "active" : ""}`} transform={`translate(${x} ${y})`}><path d="M-8 4H8L5-10H-5Z" /><rect x="-11" y="4" width="22" height="5" rx="2" /><circle className="beacon-halo" r="17" /></g>;
}
