import type { Severity } from "../../types";
export function ZoneLabel({ x, y, name, risk, severity }: { x: number; y: number; name: string; risk: number; severity: Severity }) {
  return <g className={`zone-label ${severity.toLowerCase()}`} transform={`translate(${x} ${y})`}><rect width="205" height="34" rx="8" /><text x="12" y="22">{name}</text><text x="192" y="22" textAnchor="end">RISK {Math.round(risk)}</text></g>;
}
