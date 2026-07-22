export function FlareStack({ x, y, active = false }: { x: number; y: number; active?: boolean }) {
  return <g className="flare-stack" transform={`translate(${x} ${y})`}>
    <path d="M45 160L65 15M85 160L65 15M38 120H92M42 88H88M48 56H82" className="flare-frame" />
    <path d="M28 160H102" className="steel-line" />
    {active && <g className="flare-flame" transform="translate(65 7)"><path d="M0 0C-18-17-4-38 5-49C6-34 22-27 14-11C22-17 25-25 23-31C38-15 25 7 7 9C-4 10-13 6-15-2C-17-10-11-17-6-20C-7-11-5-5 0 0Z" /></g>}
    <text x="65" y="180" textAnchor="middle" className="machine-caption">FLARE</text>
  </g>;
}
