import { Activity, CircleDot, Pause, Play, RotateCcw } from "lucide-react";
import { simulationApi } from "../../services/api";
import { usePlant } from "../../store/usePlant";
import { useClock } from "../../hooks/useClock";

export function AppHeader() {
  const state = usePlant((s) => s.state);
  const connected = usePlant((s) => s.connected);
  const endpoint = usePlant((s) => s.socketEndpoint);
  const now = useClock();

  const command = async (fn: () => Promise<unknown>) => {
    try { await fn(); } catch (error) { console.error(error); }
  };

  return (
    <header className="app-header glass-panel">
      <div className="brand-block">
        <div className="brand-mark"><Activity size={23} /></div>
        <div><strong>SAFETY NEXUS</strong><span>Industrial Intelligence Command Centre</span></div>
      </div>
      <div className="header-telemetry">
        <span className={connected ? "connection online" : "connection degraded"} title={endpoint}>
          <CircleDot size={13} /> {connected ? "LIVE STREAM" : "POLLING MODE"}
        </span>
        <span>{state?.plant_id ?? "PLANT-001"}</span>
        <span>TICK {state?.tick ?? 0}</span>
        <span>{now.toLocaleTimeString()}</span>
      </div>
      <div className="header-controls">
        <button onClick={() => command(simulationApi.start)} title="Start"><Play size={15} /></button>
        <button onClick={() => command(simulationApi.pause)} title="Pause"><Pause size={15} /></button>
        <button onClick={() => command(simulationApi.reset)} title="Reset"><RotateCcw size={15} /></button>
      </div>
    </header>
  );
}
