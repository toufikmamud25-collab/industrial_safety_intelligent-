from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


SEVERITY_PRIORITY = {
    "NORMAL": 0,
    "CAUTION": 1,
    "HIGH": 2,
    "CRITICAL": 3,
    "EMERGENCY": 4,
}


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def read_value(
    obj: Any,
    key: str,
    default: Any = None,
) -> Any:
    if obj is None:
        return default

    if isinstance(obj, dict):
        return obj.get(key, default)

    return getattr(obj, key, default)


def safe_float(
    value: Any,
    default: float = 0.0,
) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


class EmergencyResponseOrchestrator:
    """
    Creates deterministic emergency-response plans.

    Responsibilities:
    - Interpret fused and compound risk assessments.
    - Determine affected zones.
    - Determine required automatic actions.
    - Assign action priorities and dependencies.
    - Define escalation and recovery requirements.

    The SimulationEngine executes the actions generated here.
    """

    agent_id = "emergency-orchestrator"
    name = "Automatic Emergency Orchestrator"

    def __init__(self) -> None:
        self.minimum_emergency_score = 70.0
        self.immediate_evacuation_score = 85.0

    # =====================================================
    # Public API
    # =====================================================

    def should_activate(
        self,
        assessment: dict[str, Any],
    ) -> bool:
        severity = str(
            assessment.get(
                "severity",
                "NORMAL",
            )
        ).upper()

        score = safe_float(
            assessment.get(
                "final_score",
                0,
            )
        )

        requires_response = bool(
            assessment.get(
                "requires_emergency_response",
                False,
            )
        )

        return (
            requires_response
            or score >= self.minimum_emergency_score
            or severity in {
                "CRITICAL",
                "EMERGENCY",
            }
        )

    def build_plan(
        self,
        state: Any,
        assessment: dict[str, Any],
    ) -> dict[str, Any]:
        risk_context = self._build_risk_context(
            state,
            assessment,
        )

        actions = self._build_actions(
            risk_context,
        )

        exposed_workers = self._count_exposed_workers(
            state,
            set(risk_context["affected_zones"]),
        )

        plan = {
            "orchestrator": {
                "agent_id": self.agent_id,
                "name": self.name,
                "plan_created_at": now_iso(),
                "decision_mode": "AUTOMATIC",
            },
            "activation_reason": (
                risk_context[
                    "activation_reason"
                ]
            ),
            "incident_type": (
                risk_context["incident_type"]
            ),
            "incident_summary": (
                risk_context[
                    "incident_summary"
                ]
            ),
            "command_priority": (
                risk_context[
                    "command_priority"
                ]
            ),
            "affected_zones": (
                risk_context[
                    "affected_zones"
                ]
            ),
            "primary_zone": (
                risk_context["primary_zone"]
            ),
            "risk_types": (
                risk_context["risk_types"]
            ),
            "rules_triggered": (
                risk_context[
                    "rules_triggered"
                ]
            ),
            "response_objectives": (
                self._response_objectives(
                    risk_context
                )
            ),
            "actions": actions,
            "action_sequence": [
                action["id"]
                for action in actions
            ],
            "workers_exposed": exposed_workers,
            "escalation_policy": (
                self._build_escalation_policy(
                    risk_context
                )
            ),
            "recovery_requirements": (
                self._build_recovery_requirements(
                    risk_context
                )
            ),
            "estimated_response": {
                "initial_isolation_ticks": 1,
                "evacuation_ticks": (
                    max(
                        3,
                        exposed_workers * 2,
                    )
                ),
                "mitigation_ticks": (
                    self._estimate_mitigation_ticks(
                        risk_context
                    )
                ),
            },
        }

        return plan

    def evaluate(
        self,
        state: Any,
        assessment: dict[str, Any],
    ) -> dict[str, Any]:
        """
        Optional coordinator-compatible interface.
        """

        if not self.should_activate(
            assessment
        ):
            return {
                "activate": False,
                "agent_id": self.agent_id,
                "reason": (
                    "Emergency response threshold "
                    "not reached."
                ),
                "plan": None,
            }

        return {
            "activate": True,
            "agent_id": self.agent_id,
            "reason": (
                "Critical plant-risk conditions "
                "require coordinated response."
            ),
            "plan": self.build_plan(
                state,
                assessment,
            ),
        }

    # =====================================================
    # Risk interpretation
    # =====================================================

    def _build_risk_context(
        self,
        state: Any,
        assessment: dict[str, Any],
    ) -> dict[str, Any]:
        score = safe_float(
            assessment.get(
                "final_score",
                0,
            )
        )

        severity = str(
            assessment.get(
                "severity",
                "NORMAL",
            )
        ).upper()

        compound = assessment.get(
            "compound_risk",
            {},
        )

        if not isinstance(
            compound,
            dict,
        ):
            compound = {}

        affected_zones = list(
            dict.fromkeys(
                list(
                    assessment.get(
                        "affected_zones",
                        [],
                    )
                    or []
                )
                + list(
                    compound.get(
                        "affected_zones",
                        [],
                    )
                    or []
                )
            )
        )

        rules_triggered = [
            str(rule)
            for rule in (
                assessment.get(
                    "rules_triggered",
                    [],
                )
                or []
            )
        ]

        recommended_actions = [
            str(action)
            for action in (
                assessment.get(
                    "recommended_actions",
                    [],
                )
                or []
            )
        ]

        reasons = [
            str(reason)
            for reason in (
                assessment.get(
                    "reasons",
                    [],
                )
                or []
            )
        ]

        risk_types = self._extract_risk_types(
            assessment,
            compound,
            rules_triggered,
            recommended_actions,
        )

        if not affected_zones:
            affected_zones = [
                self._infer_primary_zone(
                    state,
                    rules_triggered,
                    risk_types,
                )
            ]

        primary_zone = affected_zones[0]

        incident_type = (
            self._determine_incident_type(
                risk_types
            )
        )

        activation_reason = (
            self._activation_reason(
                score,
                severity,
                incident_type,
                bool(
                    assessment.get(
                        "compound_risk_detected",
                        False,
                    )
                ),
            )
        )

        incident_summary = (
            self._incident_summary(
                primary_zone,
                affected_zones,
                incident_type,
                severity,
                score,
                reasons,
            )
        )

        return {
            "score": score,
            "severity": severity,
            "compound_detected": bool(
                assessment.get(
                    "compound_risk_detected",
                    False,
                )
            ),
            "affected_zones": affected_zones,
            "primary_zone": primary_zone,
            "rules_triggered": rules_triggered,
            "recommended_actions": (
                recommended_actions
            ),
            "reasons": reasons,
            "risk_types": risk_types,
            "incident_type": incident_type,
            "activation_reason": (
                activation_reason
            ),
            "incident_summary": (
                incident_summary
            ),
            "command_priority": (
                self._command_priority(
                    score,
                    severity,
                )
            ),
        }

    def _extract_risk_types(
        self,
        assessment: dict[str, Any],
        compound: dict[str, Any],
        rules: list[str],
        recommendations: list[str],
    ) -> list[str]:
        risk_types = {
            str(item).lower()
            for item in (
                compound.get(
                    "risk_types",
                    [],
                )
                or []
            )
        }

        searchable_text = " ".join(
            rules
            + recommendations
            + list(
                assessment.get(
                    "reasons",
                    [],
                )
                or []
            )
        ).lower()

        mappings = {
            "gas_release": (
                "gas",
                "methane",
                "ch4",
                "toxic",
                "leak",
            ),
            "fire": (
                "fire",
                "flame",
                "ignition",
                "smoke",
            ),
            "explosion": (
                "explosion",
                "blast",
                "overpressure",
            ),
            "high_pressure": (
                "pressure",
                "boiler",
                "relief",
            ),
            "equipment_failure": (
                "equipment",
                "bearing",
                "turbine",
                "vibration",
                "failure",
            ),
            "confined_space": (
                "confined",
                "oxygen",
                "o2",
                "vessel",
            ),
            "worker_exposure": (
                "worker",
                "ppe",
                "exposed",
                "personnel",
            ),
            "permit_conflict": (
                "permit",
                "hot work",
                "hot_work",
            ),
        }

        for risk_type, keywords in (
            mappings.items()
        ):
            if any(
                keyword in searchable_text
                for keyword in keywords
            ):
                risk_types.add(risk_type)

        if not risk_types:
            risk_types.add(
                "general_industrial_hazard"
            )

        return sorted(risk_types)

    def _determine_incident_type(
        self,
        risk_types: list[str],
    ) -> str:
        risks = set(risk_types)

        if {
            "gas_release",
            "fire",
        }.issubset(risks):
            return "GAS_FIRE_COMPOUND_EMERGENCY"

        if {
            "gas_release",
            "permit_conflict",
        }.issubset(risks):
            return "GAS_HOT_WORK_CONFLICT"

        if {
            "high_pressure",
            "equipment_failure",
        }.issubset(risks):
            return "PRESSURE_EQUIPMENT_FAILURE"

        if "explosion" in risks:
            return "EXPLOSION_RISK"

        if "fire" in risks:
            return "FIRE_EMERGENCY"

        if "gas_release" in risks:
            return "GAS_RELEASE"

        if "confined_space" in risks:
            return "CONFINED_SPACE_EMERGENCY"

        if "high_pressure" in risks:
            return "HIGH_PRESSURE_EMERGENCY"

        if "equipment_failure" in risks:
            return "EQUIPMENT_FAILURE"

        return "INDUSTRIAL_SAFETY_EMERGENCY"

    # =====================================================
    # Action planning
    # =====================================================

    def _build_actions(
        self,
        context: dict[str, Any],
    ) -> list[dict[str, Any]]:
        risks = set(
            context["risk_types"]
        )

        actions: list[dict[str, Any]] = []

        actions.append(
            self._action(
                action_id="ACK",
                title=(
                    "Declare emergency and notify "
                    "incident command"
                ),
                category="COMMAND",
                priority=1,
                automatic=True,
                target=(
                    context["primary_zone"]
                ),
                reason=(
                    "A coordinated command structure "
                    "is required before executing "
                    "protective actions."
                ),
            )
        )

        actions.append(
            self._action(
                action_id="SUSPEND",
                title=(
                    "Suspend hazardous permits"
                ),
                category="PERMIT_CONTROL",
                priority=2,
                automatic=True,
                target=(
                    context["affected_zones"]
                ),
                reason=(
                    "Active work permits may introduce "
                    "ignition, entry, maintenance, or "
                    "process hazards."
                ),
                depends_on=["ACK"],
            )
        )

        actions.append(
            self._action(
                action_id="ISOLATE",
                title=(
                    "Isolate affected equipment "
                    "and energy sources"
                ),
                category="PROCESS_ISOLATION",
                priority=3,
                automatic=True,
                target=(
                    context["affected_zones"]
                ),
                reason=(
                    "Prevent continued energy, fuel, "
                    "pressure, or material release."
                ),
                depends_on=["ACK"],
            )
        )

        if (
            "gas_release" in risks
            or "confined_space" in risks
        ):
            actions.append(
                self._action(
                    action_id="GAS_ISOLATION",
                    title=(
                        "Close gas supply and "
                        "process isolation valves"
                    ),
                    category="GAS_CONTROL",
                    priority=4,
                    automatic=True,
                    target=(
                        context[
                            "affected_zones"
                        ]
                    ),
                    reason=(
                        "Stopping the source is the "
                        "primary control for a gas "
                        "release."
                    ),
                    depends_on=["ISOLATE"],
                )
            )

            actions.append(
                self._action(
                    action_id="VENTILATE",
                    title=(
                        "Activate emergency "
                        "ventilation"
                    ),
                    category="ATMOSPHERE_CONTROL",
                    priority=5,
                    automatic=True,
                    target=(
                        context[
                            "affected_zones"
                        ]
                    ),
                    reason=(
                        "Reduce gas concentration and "
                        "restore safe atmospheric "
                        "conditions."
                    ),
                    depends_on=[
                        "GAS_ISOLATION"
                    ],
                )
            )

        if (
            "fire" in risks
            or "explosion" in risks
        ):
            actions.append(
                self._action(
                    action_id="SUPPRESSION",
                    title=(
                        "Activate fire suppression "
                        "systems"
                    ),
                    category="FIRE_CONTROL",
                    priority=4,
                    automatic=True,
                    target=(
                        context[
                            "affected_zones"
                        ]
                    ),
                    reason=(
                        "Suppress flame and control "
                        "thermal escalation."
                    ),
                    depends_on=["ISOLATE"],
                )
            )

        if "high_pressure" in risks:
            actions.append(
                self._action(
                    action_id="DEPRESSURIZE",
                    title=(
                        "Initiate controlled "
                        "depressurization"
                    ),
                    category="PRESSURE_CONTROL",
                    priority=4,
                    automatic=True,
                    target=(
                        context[
                            "affected_zones"
                        ]
                    ),
                    reason=(
                        "Reduce stored pressure energy "
                        "and rupture probability."
                    ),
                    depends_on=["ISOLATE"],
                )
            )

        actions.append(
            self._action(
                action_id="EVACUATE",
                title=(
                    "Evacuate exposed workers"
                ),
                category="LIFE_SAFETY",
                priority=4,
                automatic=True,
                target=(
                    context["affected_zones"]
                ),
                reason=(
                    "Remove personnel from the hazard "
                    "and possible propagation zones."
                ),
                depends_on=["ACK"],
            )
        )

        actions.append(
            self._action(
                action_id="ACCOUNT",
                title=(
                    "Verify worker accounting at "
                    "assembly point"
                ),
                category="WORKER_ACCOUNTING",
                priority=6,
                automatic=True,
                target="ASSEMBLY-01",
                reason=(
                    "Confirm that no worker remains "
                    "inside an unsafe zone."
                ),
                depends_on=["EVACUATE"],
            )
        )

        actions.append(
            self._action(
                action_id="MONITOR",
                title=(
                    "Continuously reassess sensors, "
                    "vision, workers, and equipment"
                ),
                category="RISK_MONITORING",
                priority=7,
                automatic=True,
                target=(
                    context["affected_zones"]
                ),
                reason=(
                    "Closed-loop monitoring determines "
                    "whether controls are reducing "
                    "risk."
                ),
                depends_on=["ISOLATE"],
            )
        )

        actions.append(
            self._action(
                action_id="STABILIZE",
                title=(
                    "Place plant in controlled "
                    "safe-shutdown state"
                ),
                category="RECOVERY",
                priority=8,
                automatic=True,
                target=(
                    context["affected_zones"]
                ),
                reason=(
                    "Prevent recurrence before formal "
                    "inspection and restart approval."
                ),
                depends_on=[
                    "ACCOUNT",
                    "MONITOR",
                ],
            )
        )

        return sorted(
            actions,
            key=lambda item: item[
                "priority"
            ],
        )

    def _action(
        self,
        action_id: str,
        title: str,
        category: str,
        priority: int,
        automatic: bool,
        target: Any,
        reason: str,
        depends_on: list[str] | None = None,
    ) -> dict[str, Any]:
        return {
            "id": action_id,
            "title": title,
            "category": category,
            "priority": priority,
            "status": "PENDING",
            "execution_mode": (
                "AUTOMATIC"
                if automatic
                else "MANUAL_APPROVAL"
            ),
            "target": target,
            "reason": reason,
            "depends_on": (
                depends_on or []
            ),
            "created_at": now_iso(),
        }

    # =====================================================
    # Escalation and recovery
    # =====================================================

    def _build_escalation_policy(
        self,
        context: dict[str, Any],
    ) -> dict[str, Any]:
        return {
            "immediate_escalation": (
                context["score"]
                >= self.immediate_evacuation_score
                or context["severity"]
                == "EMERGENCY"
            ),
            "escalate_if": [
                (
                    "Risk score does not decrease "
                    "within 5 simulation ticks"
                ),
                (
                    "Gas, pressure, temperature, fire, "
                    "or smoke continues increasing"
                ),
                (
                    "A worker remains missing after "
                    "evacuation"
                ),
                (
                    "Propagation probability exceeds "
                    "0.60 for another zone"
                ),
                (
                    "Primary isolation action fails"
                ),
            ],
            "escalation_actions": [
                "Expand evacuation perimeter",
                "Notify external emergency services",
                "Initiate full plant shutdown",
                "Deploy rescue and medical teams",
                "Block access to propagation zones",
            ],
        }

    def _build_recovery_requirements(
        self,
        context: dict[str, Any],
    ) -> list[dict[str, Any]]:
        requirements = [
            {
                "id": "SENSORS_SAFE",
                "description": (
                    "All affected sensors are inside "
                    "their configured safe ranges."
                ),
                "required": True,
            },
            {
                "id": "WORKERS_ACCOUNTED",
                "description": (
                    "All exposed workers are confirmed "
                    "safe at an assembly point."
                ),
                "required": True,
            },
            {
                "id": "SOURCE_ISOLATED",
                "description": (
                    "Hazard source and affected "
                    "equipment remain isolated."
                ),
                "required": True,
            },
            {
                "id": "NO_ACTIVE_PROPAGATION",
                "description": (
                    "No connected zone has critical "
                    "propagation risk."
                ),
                "required": True,
            },
            {
                "id": "CONTROLLED_SHUTDOWN",
                "description": (
                    "Affected equipment is placed in "
                    "SAFE_SHUTDOWN state."
                ),
                "required": True,
            },
            {
                "id": "RESTART_APPROVAL",
                "description": (
                    "Human inspection and restart "
                    "authorization are required before "
                    "production resumes."
                ),
                "required": True,
            },
        ]

        return requirements

    def _response_objectives(
        self,
        context: dict[str, Any],
    ) -> list[str]:
        return [
            "Protect workers from immediate exposure",
            "Stop or isolate the hazard source",
            "Prevent escalation into connected zones",
            "Stabilize process and equipment conditions",
            "Maintain continuous worker accounting",
            "Preserve incident evidence and timeline",
            "Require inspection before plant restart",
        ]

    # =====================================================
    # Utilities
    # =====================================================

    def _count_exposed_workers(
        self,
        state: Any,
        affected_zones: set[str],
    ) -> int:
        workers = read_value(
            state,
            "workers",
            {},
        )

        if not isinstance(
            workers,
            dict,
        ):
            return 0

        count = 0

        for worker in workers.values():
            worker_zone = read_value(
                worker,
                "zone_id",
            )

            exposed = bool(
                read_value(
                    worker,
                    "exposed",
                    False,
                )
            )

            if (
                exposed
                or worker_zone
                in affected_zones
            ):
                count += 1

        return count

    def _infer_primary_zone(
        self,
        state: Any,
        rules: list[str],
        risk_types: list[str],
    ) -> str:
        searchable = " ".join(
            rules + risk_types
        ).upper()

        if (
            "BOILER" in searchable
            or "PRESSURE" in searchable
        ):
            return "BOILER-01"

        if (
            "CONFINED" in searchable
            or "VESSEL" in searchable
            or "OXYGEN" in searchable
        ):
            return "VESSEL-01"

        if (
            "GAS" in searchable
            or "FIRE" in searchable
            or "HOT_WORK" in searchable
            or "HOT WORK" in searchable
        ):
            return "COKE-01"

        zones = read_value(
            state,
            "zones",
            {},
        )

        if (
            isinstance(zones, dict)
            and zones
        ):
            non_assembly_zones = [
                zone_id
                for zone_id in zones
                if zone_id
                != "ASSEMBLY-01"
            ]

            if non_assembly_zones:
                return non_assembly_zones[0]

        return "COKE-01"

    def _command_priority(
        self,
        score: float,
        severity: str,
    ) -> str:
        if (
            severity == "EMERGENCY"
            or score >= 90
        ):
            return "P1_IMMEDIATE"

        if (
            severity == "CRITICAL"
            or score >= 75
        ):
            return "P2_URGENT"

        return "P3_CONTROLLED"

    def _activation_reason(
        self,
        score: float,
        severity: str,
        incident_type: str,
        compound_detected: bool,
    ) -> str:
        compound_text = (
            "Compound risk correlation detected. "
            if compound_detected
            else ""
        )

        return (
            f"{compound_text}"
            f"{incident_type} reached "
            f"{severity} severity with a "
            f"risk score of {score:.2f}."
        )

    def _incident_summary(
        self,
        primary_zone: str,
        affected_zones: list[str],
        incident_type: str,
        severity: str,
        score: float,
        reasons: list[str],
    ) -> str:
        reason_text = (
            "; ".join(reasons[:3])
            if reasons
            else (
                "Multiple safety indicators "
                "exceeded safe operating limits."
            )
        )

        return (
            f"{incident_type} detected in "
            f"{primary_zone}, affecting "
            f"{len(affected_zones)} zone(s). "
            f"Severity: {severity}. "
            f"Risk score: {score:.2f}. "
            f"{reason_text}"
        )

    def _estimate_mitigation_ticks(
        self,
        context: dict[str, Any],
    ) -> int:
        risk_count = len(
            context["risk_types"]
        )

        zone_count = len(
            context["affected_zones"]
        )

        score_factor = int(
            context["score"] / 20
        )

        return max(
            5,
            risk_count * 2
            + zone_count * 2
            + score_factor,
        )