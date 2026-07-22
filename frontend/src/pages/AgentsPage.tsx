import { PageHeading } from "../components/layout/PageHeading";
import { usePlant } from "../store/usePlant";
import { AgentStatusPanel } from "../panels/AgentStatusPanel";
import { CompoundRiskPanel } from "../panels/CompoundRiskPanel";
import { AICommanderPanel } from "../panels/AICommanderPanel";
export function AgentsPage(){const s=usePlant(x=>x.state);if(!s)return <div className="page-loading">Loading agents…</div>;return <div className="standard-page"><PageHeading eyebrow="MULTI-AGENT SYSTEM" title="Agent Operations" description="Live reasoning status, risk fusion, and emergency orchestration."/><div className="dashboard-grid"><AgentStatusPanel state={s}/><CompoundRiskPanel state={s}/><AICommanderPanel state={s}/></div></div>}
