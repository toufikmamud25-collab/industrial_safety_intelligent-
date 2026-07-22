export function Drone({ x, y, active = true }: { x: number; y: number; active?: boolean }) {
  if (!active) return null;
  return <g className="drone" transform={`translate(${x} ${y})`}><rect x="-13" y="-5" width="26" height="10" rx="5" /><path d="M-13 0H-27M13 0H27" /><circle cx="-31" cy="0" r="6" /><circle cx="31" cy="0" r="6" /><circle cy="8" r="3" /></g>;
}
