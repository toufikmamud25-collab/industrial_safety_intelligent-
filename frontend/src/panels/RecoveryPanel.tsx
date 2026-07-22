import type { EmergencyState } from "../types";
import { GlassCard } from "../components/ui/GlassCard";
import { ProgressBar } from "../components/ui/ProgressBar";
export function RecoveryPanel({ emergency }: { emergency: EmergencyState }) {
  return <GlassCard eyebrow="RECOVERY ENGINE" title="Stabilisation"><ProgressBar value={emergency.recovery_progress ?? 0} label="RECOVERY PROGRESS" /><div className="flag-row"><span className={emergency.permit_suspended ? "done" : ""}>Permit lockout</span><span className={emergency.equipment_isolated ? "done" : ""}>Isolation</span><span className={emergency.worker_accounting_confirmed ? "done" : ""}>Accounting</span></div></GlassCard>;
}
