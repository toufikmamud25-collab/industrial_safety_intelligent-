export function Forklift({ x, y, moving = true }: { x: number; y: number; moving?: boolean }) {
  return <g className={`forklift ${moving ? "moving" : ""}`} transform={`translate(${x} ${y})`}><rect x="-22" y="-14" width="36" height="26" rx="5" /><path d="M14-12H24V15H39M24-2H38" /><circle cx="-13" cy="15" r="6" /><circle cx="11" cy="15" r="6" /></g>;
}
