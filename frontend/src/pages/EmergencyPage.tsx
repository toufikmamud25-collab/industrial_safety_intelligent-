import { PageHeading } from "../components/layout/PageHeading";
import { usePlant } from "../store/usePlant";
import { IncidentCommandPanel } from "../panels/IncidentCommandPanel";
import { AICommanderPanel } from "../panels/AICommanderPanel";
import { WorkerAccountingPanel } from "../panels/WorkerAccountingPanel";
import { RecoveryPanel } from "../panels/RecoveryPanel";
import { TimelinePanel } from "../panels/TimelinePanel";
export function EmergencyPage(){const s=usePlant(x=>x.state);if(!s)return <div className="page-loading">Loading emergency command…</div>;return <div className="standard-page"><PageHeading eyebrow="INCIDENT RESPONSE" title="Emergency Command" description="Response plan, worker accounting, mitigation, and recovery."/><div className="emergency-grid"><IncidentCommandPanel state={s}/><AICommanderPanel state={s}/><WorkerAccountingPanel workers={Object.values(s.workers)}/><RecoveryPanel emergency={s.emergency}/><TimelinePanel events={s.timeline}/></div></div>}
