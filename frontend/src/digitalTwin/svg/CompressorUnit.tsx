export function CompressorUnit({ x, y, running = true }: { x: number; y: number; running?: boolean }) {
  return <g className={`compressor-unit ${running ? "running" : ""}`} transform={`translate(${x} ${y})`}>
    <rect x="8" y="35" width="140" height="72" rx="12" className="machine-shell" />
    <circle cx="55" cy="70" r="28" className="compressor-wheel" />
    <circle cx="55" cy="70" r="9" className="compressor-hub" />
    <path d="M55 43V97M28 70H82M36 51L74 89M74 51L36 89" className="compressor-blades" />
    <rect x="92" y="50" width="42" height="38" rx="6" className="motor" />
    <path d="M20 107V126M136 107V126M8 126H148" className="steel-line" />
    <text x="78" y="145" textAnchor="middle" className="machine-caption">COMPRESSOR</text>
  </g>;
}
