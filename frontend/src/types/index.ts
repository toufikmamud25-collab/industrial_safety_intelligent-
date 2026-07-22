export type Severity = "NORMAL" | "CAUTION" | "HIGH" | "CRITICAL" | "EMERGENCY";

export interface Zone {
  id: string; name: string; x: number; y: number; risk_score: number;
  severity: Severity; gas_cloud_radius: number; smoke_level: number;
  alarm_active: boolean; exits_blocked: boolean;
}
export interface Sensor {
  id: string; zone_id: string; sensor_type: string; value: number; unit: string;
  safe_min?: number | null; safe_max?: number | null; warning_min?: number | null;
  warning_max?: number | null; critical_min?: number | null; critical_max?: number | null;
  trend: string; rate_of_change: number; anomaly_score: number; confidence: number;
  status: string; history: { tick?: number; t?: number; value: number }[];
}
export interface Equipment {
  id: string; zone_id: string; name: string; equipment_type: string; health: number;
  operating_state: string; load: number; temperature: number; pressure: number;
  vibration: number; failure_probability: number; remaining_useful_life_hours: number;
  maintenance_overdue: boolean; isolated: boolean;
}
export interface Worker {
  id: string; name: string; role: string; zone_id: string; x: number; y: number;
  target_x?: number | null; target_y?: number | null; authorized: boolean;
  ppe_compliant: boolean; exposed: boolean; exposure_seconds: number;
  evacuation_status: string; last_movement_tick: number;
}
export interface Permit {
  id: string; permit_type: string; zone_id: string; status: string; valid: boolean;
  risk_score: number; approvals_complete: boolean; expires_in_seconds: number;
  suspended_reason?: string | null;
}
export interface Vision {
  camera_id: string; zone_id: string; smoke_confidence: number; fire_confidence: number;
  worker_count: number; ppe_violations: number; restricted_entry: boolean; camera_status: string;
}
export interface TimelineEvent {
  tick: number; simulation_time: number; timestamp: string; severity: Severity;
  message: string; event_type: string;
}
export interface AgentResult {
  agent: string; score: number; confidence: number; reasons?: string[];
  recommended_actions?: string[];
}
export interface RiskAssessment {
  assessment_id?: string; final_score: number; severity: Severity; confidence: number;
  base_score?: number; temporal_bonus?: number; spatial_bonus?: number;
  compound_bonus?: number; mitigation_credit?: number; rules_triggered?: string[];
  triggering_conditions?: string[]; reasons?: string[]; agents?: AgentResult[];
}
export interface EmergencyAction {
  id?: string; action?: string; label?: string; status: string; approval_role?: string;
  affected_count?: number; details?: string;
}
export interface EmergencyState {
  incident_id?: string; incident_type?: string; affected_zone?: string; affected_zones?: string[];
  workers_exposed: number; workers_evacuated: number; missing_workers: number;
  team_status?: string; response_state?: string; recovery_progress?: number;
  current_risk_score?: number; acknowledged: boolean; permit_suspended: boolean;
  equipment_isolated: boolean; evacuation_started: boolean;
  worker_accounting_confirmed?: boolean; compound_risk_detected?: boolean;
  compound_risk_score?: number; actions?: EmergencyAction[]; automatic_actions?: EmergencyAction[];
}
export interface PlantState {
  plant_id: string; tick: number; simulation_time_seconds: number; running: boolean;
  speed: number; scenario: string; stage: string; seed: number; auto_response: boolean;
  human_approval_mode: boolean; plant_risk: number; severity: Severity;
  active_incident_id?: string | null; sensors: Record<string, Sensor>;
  equipment: Record<string, Equipment>; workers: Record<string, Worker>;
  permits: Record<string, Permit>; vision: Record<string, Vision>;
  zones: Record<string, Zone>; timeline: TimelineEvent[];
  agent_decisions: RiskAssessment[]; emergency: EmergencyState;
  enabled_agents: Record<string, boolean>; injections: Record<string, boolean>;
}
export interface EventEnvelope {
  event_id?: string; event_type: string; timestamp?: string; severity?: Severity;
  payload: any; metadata?: Record<string, unknown>;
}
export interface LayoutZone extends Zone {
  layoutX: number; layoutY: number; width: number; height: number; kind: string;
}
