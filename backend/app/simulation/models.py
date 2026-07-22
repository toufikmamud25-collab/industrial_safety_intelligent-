from __future__ import annotations
from dataclasses import dataclass, field, asdict
from typing import Any
import copy

@dataclass
class SensorState:
    id: str; zone_id: str; sensor_type: str; value: float; unit: str
    safe_min: float|None=None; safe_max: float|None=None
    warning_min: float|None=None; warning_max: float|None=None
    critical_min: float|None=None; critical_max: float|None=None
    trend: str="stable"; rate_of_change: float=0.0; anomaly_score: float=0.0
    confidence: float=0.98; status: str="online"; history: list[dict[str,Any]]=field(default_factory=list)

@dataclass
class EquipmentState:
    id: str; zone_id: str; name: str; equipment_type: str; health: float
    operating_state: str="RUNNING"; load: float=70.0; temperature: float=40.0
    pressure: float=1.0; vibration: float=2.0; failure_probability: float=0.05
    remaining_useful_life_hours: float=1500; maintenance_overdue: bool=False; isolated: bool=False

@dataclass
class WorkerState:
    id: str; name: str; role: str; zone_id: str; x: float; y: float
    target_x: float|None=None; target_y: float|None=None; authorized: bool=True
    ppe_compliant: bool=True; exposed: bool=False; exposure_seconds: int=0
    evacuation_status: str="NONE"; last_movement_tick: int=0

@dataclass
class PermitState:
    id: str; permit_type: str; zone_id: str; status: str="INACTIVE"; valid: bool=True
    risk_score: float=5.0; approvals_complete: bool=True; expires_in_seconds: int=3600
    suspended_reason: str|None=None

@dataclass
class VisionState:
    camera_id: str; zone_id: str; smoke_confidence: float=0.0; fire_confidence: float=0.0
    worker_count: int=0; ppe_violations: int=0; restricted_entry: bool=False
    camera_status: str="online"

@dataclass
class ZoneState:
    id: str; name: str; x: float; y: float; risk_score: float=8.0
    severity: str="NORMAL"; gas_cloud_radius: float=0.0; smoke_level: float=0.0
    alarm_active: bool=False; exits_blocked: bool=False

@dataclass
class SimulationState:
    plant_id: str="PLANT-001"; tick: int=0; simulation_time_seconds: int=0
    running: bool=False; speed: float=1.0; scenario: str="normal_operation"; stage: str="NORMAL"
    seed: int=42; auto_response: bool=False; human_approval_mode: bool=True
    plant_risk: float=8.0; severity: str="NORMAL"; active_incident_id: str|None=None
    sensors: dict[str,SensorState]=field(default_factory=dict)
    equipment: dict[str,EquipmentState]=field(default_factory=dict)
    workers: dict[str,WorkerState]=field(default_factory=dict)
    permits: dict[str,PermitState]=field(default_factory=dict)
    vision: dict[str,VisionState]=field(default_factory=dict)
    zones: dict[str,ZoneState]=field(default_factory=dict)
    timeline: list[dict[str,Any]]=field(default_factory=list)
    agent_decisions: list[dict[str,Any]]=field(default_factory=list)
    emergency: dict[str,Any]=field(default_factory=dict)
    enabled_agents: dict[str,bool]=field(default_factory=lambda:{
        "sensor":True,"equipment":True,"permit":True,"vision":True,"worker":True,
        "shift":True,"compliance":True,"incident_pattern":True,"risk_fusion":True,"emergency":True})
    injections: dict[str,bool]=field(default_factory=dict)

    def snapshot(self)->dict[str,Any]:
        return copy.deepcopy(asdict(self))
