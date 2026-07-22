export function BoilerUnit({ x, y, active = true }: { x: number; y: number; active?: boolean }) {
  return <g className={`boiler-unit ${active ? "active" : ""}`} transform={`translate(${x} ${y})`}>
    <rect x="18" y="20" width="105" height="92" rx="10" className="machine-shell" />
    <rect x="35" y="36" width="72" height="50" rx="7" className="machine-core" />
    <path d="M28 112V135M112 112V135M13 135H128" className="steel-line" />
    <path d="M50 36V8M92 36V8" className="stack-line" />
    <path d="M46 8H56V-18H46ZM88 8H98V-26H88Z" className="stack" />
    <circle cx="71" cy="61" r="14" className="gauge" /><path d="M71 61L80 53" className="gauge-needle" />
    <text x="71" y="154" textAnchor="middle" className="machine-caption">BOILER</text>
  </g>;
}
