export function ReactorUnit({ x, y, alert = false }: { x: number; y: number; alert?: boolean }) {
  return <g className={`reactor-unit ${alert ? "alert" : ""}`} transform={`translate(${x} ${y})`}>
    <ellipse cx="78" cy="25" rx="47" ry="18" className="vessel-top" />
    <rect x="31" y="25" width="94" height="104" className="vessel-body" />
    <ellipse cx="78" cy="129" rx="47" ry="18" className="vessel-bottom" />
    <path d="M48 141V162M108 141V162M36 162H120" className="steel-line" />
    <path d="M78 7V-18M78-18H126" className="pipe-small" />
    <circle cx="78" cy="76" r="18" className="reactor-window" />
    <text x="78" y="181" textAnchor="middle" className="machine-caption">REACTOR</text>
  </g>;
}
