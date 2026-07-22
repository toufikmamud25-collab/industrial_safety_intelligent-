export function Valve({ x, y, closed }: { x: number; y: number; closed: boolean }) {
  return <g className={`industrial-valve ${closed ? "closed" : ""}`} transform={`translate(${x} ${y})`}>
    <circle r="15" /><path d="M-10-10L10 10M10-10L-10 10" /><path d="M0-15V-27M-12-27H12" />
  </g>;
}
