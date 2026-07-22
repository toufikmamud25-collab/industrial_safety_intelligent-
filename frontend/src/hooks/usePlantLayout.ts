import { useMemo } from "react";
import type { LayoutZone, PlantState, Worker } from "../types";

const slots = [
  { x: 100, y: 120, kind: "utilities" },
  { x: 405, y: 95, kind: "reactor" },
  { x: 730, y: 120, kind: "storage" },
  { x: 110, y: 410, kind: "compressor" },
  { x: 430, y: 400, kind: "process" },
  { x: 755, y: 405, kind: "control" },
  { x: 1010, y: 190, kind: "flare" },
  { x: 1010, y: 450, kind: "warehouse" },
];

const stableHash = (value: string) =>
  [...value].reduce((sum, char) => ((sum * 31 + char.charCodeAt(0)) >>> 0), 7);

const zoneKind = (name: string, fallback: string) => {
  const v = name.toLowerCase();
  if (v.includes("react")) return "reactor";
  if (v.includes("tank") || v.includes("gas") || v.includes("storage")) return "storage";
  if (v.includes("boiler") || v.includes("utility")) return "utilities";
  if (v.includes("compress")) return "compressor";
  if (v.includes("control")) return "control";
  if (v.includes("flare")) return "flare";
  if (v.includes("warehouse")) return "warehouse";
  return fallback;
};

export function usePlantLayout(state: PlantState) {
  return useMemo(() => {
    const sourceZones = Object.values(state.zones);
    const assembly = sourceZones.find((z) => z.id.toLowerCase().includes("assembly"));
    const processZones = sourceZones.filter((z) => z !== assembly);

    const zones: LayoutZone[] = processZones.map((zone, index) => {
      const slot = slots[index % slots.length];
      return {
        ...zone,
        layoutX: slot.x,
        layoutY: slot.y,
        width: slot.kind === "storage" ? 235 : 220,
        height: 145,
        kind: zoneKind(zone.name, slot.kind),
      };
    });

    const zoneMap = Object.fromEntries(zones.map((z) => [z.id, z]));
    const workerGroups: Record<string, Worker[]> = {};
    Object.values(state.workers).forEach((worker) => {
      (workerGroups[worker.zone_id] ??= []).push(worker);
    });

    const workerPositions = Object.values(state.workers).map((worker) => {
      const zone = zoneMap[worker.zone_id];
      if (!zone) {
        return { worker, x: 1080 + (stableHash(worker.id) % 80), y: 610 };
      }
      const group = workerGroups[worker.zone_id] ?? [];
      const index = group.findIndex((w) => w.id === worker.id);
      const col = index % 4;
      const row = Math.floor(index / 4);
      return {
        worker,
        x: zone.layoutX + 40 + col * 38,
        y: zone.layoutY + zone.height + 38 + row * 34,
      };
    });

    return {
      zones,
      assembly: assembly
        ? { ...assembly, layoutX: 1040, layoutY: 600, width: 190, height: 82, kind: "assembly" }
        : undefined,
      workerPositions,
    };
  }, [state]);
}
