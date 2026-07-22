import type { PlantState } from "../types";
import { usePlantLayout } from "../hooks/usePlantLayout";
import { SvgDefs } from "./svg/SvgDefs";
import { IndustrialGround } from "./svg/IndustrialGround";
import { BoilerUnit } from "./svg/BoilerUnit";
import { ReactorUnit } from "./svg/ReactorUnit";
import { TankFarm } from "./svg/TankFarm";
import { CompressorUnit } from "./svg/CompressorUnit";
import { ControlRoom } from "./svg/ControlRoom";
import { FlareStack } from "./svg/FlareStack";
import { Warehouse } from "./svg/Warehouse";
import { PipeSegment } from "./svg/PipeSegment";
import { Valve } from "./svg/Valve";
import { GasCloud } from "./svg/GasCloud";
import { FireEffect } from "./svg/FireEffect";
import { SmokeEffect } from "./svg/SmokeEffect";
import { AlarmBeacon } from "./svg/AlarmBeacon";
import { Worker } from "./svg/Worker";
import { EvacuationPath } from "./svg/EvacuationPath";
import { EmergencyTruck } from "./svg/EmergencyTruck";
import { Forklift } from "./svg/Forklift";
import { Drone } from "./svg/Drone";
import { Camera } from "./svg/Camera";
import { RiskHalo } from "./svg/RiskHalo";
import { ZoneLabel } from "./svg/ZoneLabel";
import { SensorTag } from "./svg/SensorTag";

const equipmentFor = (kind: string, x: number, y: number, risk: number) => {
  if (kind === "reactor") return <ReactorUnit x={x + 30} y={y + 28} alert={risk >= 70} />;
  if (kind === "storage") return <TankFarm x={x + 25} y={y + 30} />;
  if (kind === "compressor") return <CompressorUnit x={x + 25} y={y + 25} />;
  if (kind === "control") return <ControlRoom x={x + 10} y={y + 15} />;
  if (kind === "flare") return <FlareStack x={x + 55} y={y + 5} active={risk >= 60} />;
  if (kind === "warehouse") return <Warehouse x={x + 20} y={y + 15} />;
  return <BoilerUnit x={x + 35} y={y + 15} active />;
};

export function PlantScene({ state }: { state: PlantState }) {
  const layout = usePlantLayout(state);
  const emergency = Boolean(state.active_incident_id);
  const affected = new Set(state.emergency.affected_zones ?? (state.emergency.affected_zone ? [state.emergency.affected_zone] : []));

  return (
    <div className="plant-scene-shell glass-panel">
      <div className="scene-toolbar">
        <div><span>SCADA VIEW</span><strong>PROCESS FLOOR / DIGITAL TWIN</strong></div>
        <div className="scene-legend"><span><i className="safe" />Normal</span><span><i className="warning" />Warning</span><span><i className="danger" />Emergency</span><span><i className="gas" />Gas cloud</span></div>
      </div>
      <div className="scene-scroll">
        <svg viewBox="0 0 1320 760" aria-label="Professional industrial SCADA digital twin">
          <SvgDefs /><IndustrialGround />
          {layout.zones.slice(0, -1).map((zone, index) => {
            const next = layout.zones[index + 1];
            const d = `M${zone.layoutX + 175} ${zone.layoutY + 72}C${zone.layoutX + 260} ${zone.layoutY + 72},${next.layoutX - 65} ${next.layoutY + 72},${next.layoutX + 10} ${next.layoutY + 72}`;
            return <g key={`pipe-${zone.id}`}><PipeSegment d={d} emergency={emergency && (affected.has(zone.id) || affected.has(next.id))} /><Valve x={(zone.layoutX + next.layoutX) / 2 + 90} y={(zone.layoutY + next.layoutY) / 2 + 72} closed={emergency} /></g>;
          })}

          {layout.zones.map((zone) => {
            const camera = Object.values(state.vision).find((v) => v.zone_id === zone.id);
            const fire = Number(camera?.fire_confidence ?? 0);
            const smoke = Math.max(Number(camera?.smoke_confidence ?? 0), Number(zone.smoke_level ?? 0));
            const sensor = Object.values(state.sensors).find((s) => s.zone_id === zone.id);
            return <g key={zone.id}>
              <RiskHalo x={zone.layoutX + 110} y={zone.layoutY + 82} risk={zone.risk_score} />
              {equipmentFor(zone.kind, zone.layoutX, zone.layoutY, zone.risk_score)}
              <ZoneLabel x={zone.layoutX} y={zone.layoutY - 28} name={zone.name} risk={zone.risk_score} severity={zone.severity} />
              <AlarmBeacon x={zone.layoutX + 195} y={zone.layoutY + 6} active={zone.alarm_active} />
              <Camera x={zone.layoutX + 188} y={zone.layoutY + 130} active={camera?.camera_status !== "offline"} />
              <GasCloud x={zone.layoutX + 110} y={zone.layoutY + 85} radius={zone.gas_cloud_radius} />
              <SmokeEffect x={zone.layoutX + 130} y={zone.layoutY + 45} level={smoke} />
              <FireEffect x={zone.layoutX + 145} y={zone.layoutY + 115} intensity={fire} />
              {sensor && <SensorTag x={zone.layoutX + 5} y={zone.layoutY + 155} label={sensor.sensor_type.toUpperCase()} value={`${sensor.value.toFixed(1)} ${sensor.unit}`} alert={sensor.anomaly_score > .65} />}
            </g>;
          })}

          {layout.workerPositions.map(({ worker, x, y }) => <g key={worker.id}>
            <EvacuationPath x1={x} y1={y} x2={layout.assembly?.layoutX ?? 1130} y2={layout.assembly?.layoutY ?? 650} active={worker.evacuation_status === "EVACUATING"} />
            <Worker worker={worker} x={x} y={y} />
          </g>)}

          {layout.assembly && <g className="assembly-point" transform={`translate(${layout.assembly.layoutX} ${layout.assembly.layoutY})`}><rect width="210" height="75" rx="14" /><text x="16" y="26">ASSEMBLY POINT</text><text x="16" y="52">SAFE: {layout.workerPositions.filter((p) => p.worker.evacuation_status === "SAFE").length}</text></g>}
          <Forklift x={920} y={640} moving={!emergency} />
          <EmergencyTruck x={200} y={700} active={emergency} />
          <Drone x={720} y={60} active />
          {emergency && <g className="scene-emergency-banner" transform="translate(465 18)"><rect width="390" height="44" rx="9" /><text x="195" y="28" textAnchor="middle">AUTOMATIC EMERGENCY RESPONSE ACTIVE</text></g>}
        </svg>
      </div>
    </div>
  );
}
