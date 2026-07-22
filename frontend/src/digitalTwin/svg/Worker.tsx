import type { Worker as WorkerType } from "../../types";
export function Worker({ worker, x, y }: { worker: WorkerType; x: number; y: number }) {
  const color = worker.evacuation_status === "SAFE" ? "#52e0a4" : worker.exposed ? "#ff315c" : !worker.ppe_compliant ? "#ffbd48" : "#48d8ff";
  return <g className={`worker ${worker.exposed ? "exposed" : ""} ${worker.evacuation_status === "EVACUATING" ? "evacuating" : ""}`} transform={`translate(${x} ${y})`}><circle cy="-9" r="5" fill={color} /><path d="M0-3V12M-8 4H8M0 12L-7 22M0 12L7 22" stroke={color} strokeWidth="4" strokeLinecap="round" /><circle className="worker-pulse" r="20" /><text y="35" textAnchor="middle">{worker.name.split(" ")[0]}</text></g>;
}
