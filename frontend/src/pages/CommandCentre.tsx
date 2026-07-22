import { useState } from "react";
import { Activity, BarChart3, BookOpen, BrainCircuit, Factory, ShieldCheck, Siren } from "lucide-react";
import { AppHeader } from "../components/layout/AppHeader";
import { NavigationRail } from "../components/layout/NavigationRail";
import { DigitalTwinPage } from "./DigitalTwinPage";
import { DashboardPage } from "./DashboardPage";
import { AgentsPage } from "./AgentsPage";
import { EmergencyPage } from "./EmergencyPage";
import { OperationsPage } from "./OperationsPage";
import { RAGPage } from "./RAGPage";
import { GovernancePage } from "./GovernancePage";

type View = "twin"|"dashboard"|"agents"|"emergency"|"operations"|"rag"|"governance";
const tabs = [
  ["twin","Digital Twin",Factory],["dashboard","Safety Dashboard",BarChart3],
  ["agents","Agent Operations",BrainCircuit],["emergency","Emergency Command",Siren],
  ["operations","Operations",ShieldCheck],["rag","Safety Assistant",BookOpen],
  ["governance","Governance",Activity],
] as const;

export function CommandCentre() {
  const [view,setView]=useState<View>("twin");
  return <div className="app-shell"><AppHeader/><NavigationRail tabs={tabs} active={view} onChange={setView}/><main className="workspace">
    {view==="twin"&&<DigitalTwinPage/>}{view==="dashboard"&&<DashboardPage/>}{view==="agents"&&<AgentsPage/>}
    {view==="emergency"&&<EmergencyPage/>}{view==="operations"&&<OperationsPage/>}{view==="rag"&&<RAGPage/>}{view==="governance"&&<GovernancePage/>}
  </main></div>;
}
