import { PageHeading } from "../components/layout/PageHeading";
import { MetricTile } from "../components/ui/MetricTile";
import { Activity, AlertTriangle, HardHat, Radio, ShieldAlert, Wrench } from "lucide-react";
import { usePlant } from "../store/usePlant";
import { SensorMatrixPanel } from "../panels/SensorMatrixPanel";
import { EquipmentHealthPanel } from "../panels/EquipmentHealthPanel";
import { WorkerAccountingPanel } from "../panels/WorkerAccountingPanel";
import { PermitPanel } from "../panels/PermitPanel";

export function DashboardPage() {
  const s=usePlant(x=>x.state); if(!s)return <div className="page-loading">Loading dashboard…</div>;
  return <div className="standard-page"><PageHeading eyebrow="PLANT ANALYTICS" title="Safety Intelligence Dashboard" description="Operational risk, exposure, maintenance, permits, and sensor health."/>
    <div className="metric-grid"><MetricTile label="Overall Risk" value={Math.round(s.plant_risk)} note={s.severity} icon={<Activity/>}/><MetricTile label="Active Incident" value={s.active_incident_id?1:0} note="LIVE" icon={<AlertTriangle/>}/><MetricTile label="Workers Exposed" value={Object.values(s.workers).filter(w=>w.exposed).length} note="PERSONNEL" icon={<HardHat/>}/><MetricTile label="Assets at Risk" value={Object.values(s.equipment).filter(e=>e.health<60).length} note="HEALTH < 60" icon={<Wrench/>}/><MetricTile label="Unsafe Permits" value={Object.values(s.permits).filter(p=>!p.valid||p.risk_score>60).length} note="CONFLICTS" icon={<ShieldAlert/>}/><MetricTile label="Sensors Offline" value={Object.values(s.sensors).filter(v=>v.status!=="online").length} note="NETWORK" icon={<Radio/>}/></div>
    <div className="dashboard-grid"><SensorMatrixPanel sensors={Object.values(s.sensors)}/><EquipmentHealthPanel equipment={Object.values(s.equipment)}/><WorkerAccountingPanel workers={Object.values(s.workers)}/><PermitPanel permits={Object.values(s.permits)}/></div>
  </div>;
}
