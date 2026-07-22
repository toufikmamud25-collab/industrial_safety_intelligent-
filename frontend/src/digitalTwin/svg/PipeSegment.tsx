export function PipeSegment({ d, emergency = false }: { d: string; emergency?: boolean }) {
  return <g className={`pipe-segment ${emergency ? "emergency" : ""}`}><path d={d} className="pipe-shadow" /><path d={d} className="pipe-body" /><path d={d} className="pipe-flow" /></g>;
}
