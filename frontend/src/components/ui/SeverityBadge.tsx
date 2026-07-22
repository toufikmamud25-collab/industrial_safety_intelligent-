import type { Severity } from "../../types";
export function SeverityBadge({ severity }: { severity: Severity }) {
  return <span className={`severity-badge ${severity.toLowerCase()}`}>{severity}</span>;
}
