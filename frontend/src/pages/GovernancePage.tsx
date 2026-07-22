import { PageHeading } from "../components/layout/PageHeading";
import { GlassCard } from "../components/ui/GlassCard";
import { usePlant } from "../store/usePlant";
export function GovernancePage() {
  const s = usePlant((x) => x.state);
  console.log("Governance state:", s);
  const rows = [
    ["Human approval", s?.human_approval_mode ? "ENABLED" : "DISABLED"],
    ["Automatic response", s?.auto_response ? "ENABLED" : "DISABLED"],
    [
      "Worker accounting",
      s?.emergency.worker_accounting_confirmed ? "CONFIRMED" : "PENDING",
    ],
    ["Permit lockout", s?.emergency.permit_suspended ? "ACTIVE" : "CLEAR"],
    ["Asset isolation", s?.emergency.equipment_isolated ? "ACTIVE" : "CLEAR"],
  ];
  return (
    <div className="standard-page">
      <PageHeading
        eyebrow="AI ASSURANCE"
        title="Governance"
        description="Auditability, safeguards, approvals, and human oversight."
      />
      <div className="governance-grid">
        {rows.map(([a, b]) => (
          <GlassCard key={a} eyebrow="CONTROL" title={a} value={b} />
        ))}
      </div>
    </div>
  );
}
