import { PlantScene } from "../digitalTwin/PlantScene";
import { PageHeading } from "../components/layout/PageHeading";
import { SeverityBadge } from "../components/ui/SeverityBadge";
import { usePlant } from "../store/usePlant";
import { IncidentCommandPanel } from "../panels/IncidentCommandPanel";
import { AICommanderPanel } from "../panels/AICommanderPanel";
import { TimelinePanel } from "../panels/TimelinePanel";
import { CompoundRiskPanel } from "../panels/CompoundRiskPanel";
import { RecoveryPanel } from "../panels/RecoveryPanel";
import { WorkerAccountingPanel } from "../panels/WorkerAccountingPanel";

export function DigitalTwinPage() {
  const state = usePlant(s=>s.state);
  if(!state)return <div className="page-loading">Loading industrial digital twin…</div>;
  return <div className={`digital-twin-page ${state.active_incident_id?"emergency-active":""}`}>
    <section className="twin-main">
      <PageHeading eyebrow="PLANT-001 / LIVE OPERATIONS" title="Industrial Digital Twin" description="Process equipment, personnel, hazards, and autonomous emergency response." actions={<div className="heading-metrics"><article><span>RISK</span><strong>{Math.round(state.plant_risk)}</strong></article><SeverityBadge severity={state.severity}/><article><span>SCENARIO</span><strong>{state.scenario.replaceAll("_"," ")}</strong></article></div>} />
      <PlantScene state={state}/>
      <div className="twin-bottom-grid"><CompoundRiskPanel state={state}/><RecoveryPanel emergency={state.emergency}/><WorkerAccountingPanel workers={Object.values(state.workers)}/></div>
    </section>
    <aside className="command-column"><IncidentCommandPanel state={state}/><AICommanderPanel state={state}/><TimelinePanel events={state.timeline}/></aside>
  </div>;
}
