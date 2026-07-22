from __future__ import annotations

from typing import Any

from app.agents.base import AgentDecision, BaseAgent
from app.simulation.models import SimulationState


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


def clamp(
    value: float,
    minimum: float = 0.0,
    maximum: float = 100.0,
) -> float:
    return max(
        minimum,
        min(maximum, value),
    )


class IncidentPatternAgent(BaseAgent):
    """
    Detects whether the CURRENT plant condition resembles
    a known historical incident pattern.

    Important:
    - The selected scenario name is used only as context.
    - It does not directly determine the risk score.
    - The score falls naturally when sensors, vision,
      permits, equipment, and worker conditions improve.
    """

    agent_id = "incident_pattern"
    agent_name = "Incident Pattern Agent"

    HISTORICAL_PATTERNS = {
        "gas_hot_work": {
            "incident_id": "SIM-HIST-001",
            "description": (
                "Previous gas buildup during hot work "
                "followed ventilation degradation."
            ),
            "recommended_action": (
                "Verify gas isolation, suspend hot-work "
                "permits, and increase ventilation."
            ),
        },
        "confined_space": {
            "incident_id": "SIM-HIST-002",
            "description": (
                "Previous oxygen-deficiency near miss "
                "involved absent standby supervision."
            ),
            "recommended_action": (
                "Maintain ventilation, confirm standby "
                "supervision, and evacuate exposed workers."
            ),
        },
        "boiler_pressure": {
            "incident_id": "SIM-HIST-003",
            "description": (
                "Previous pressure excursion involved a "
                "degraded relief valve."
            ),
            "recommended_action": (
                "Isolate the boiler, verify relief systems, "
                "and reduce operating pressure."
            ),
        },
        "fire_smoke": {
            "incident_id": "SIM-HIST-004",
            "description": (
                "Previous occupied-zone fire began with "
                "CCTV smoke confirmation."
            ),
            "recommended_action": (
                "Activate suppression, isolate energy, "
                "and evacuate affected zones."
            ),
        },
        "shift_handover": {
            "incident_id": "SIM-HIST-005",
            "description": (
                "Previous unsafe restart followed incomplete "
                "isolation handover."
            ),
            "recommended_action": (
                "Revalidate isolation, review shift handover, "
                "and block restart until verified."
            ),
        },
    }

    def evaluate(
        self,
        state: SimulationState,
    ) -> AgentDecision:
        features = self._extract_features(state)

        pattern_results = {
            "gas_hot_work": self._score_gas_hot_work(
                state,
                features,
            ),
            "confined_space": self._score_confined_space(
                state,
                features,
            ),
            "boiler_pressure": self._score_boiler_pressure(
                state,
                features,
            ),
            "fire_smoke": self._score_fire_smoke(
                state,
                features,
            ),
            "shift_handover": self._score_shift_handover(
                state,
                features,
            ),
        }

        matched_pattern, result = max(
            pattern_results.items(),
            key=lambda item: item[1]["score"],
        )

        score = round(
            clamp(
                safe_float(
                    result["score"],
                    0.0,
                )
            ),
            1,
        )

        metadata = self.HISTORICAL_PATTERNS[
            matched_pattern
        ]

        if score < 25:
            reasons = [
                (
                    "No close historical incident pattern "
                    "is currently active."
                )
            ]

            recommended_actions = [
                "Continue monitoring current plant conditions."
            ]

            evidence = {
                "matched_pattern": None,
                "similar_incident_id": None,
                "scenario_context": read_value(
                    state,
                    "scenario",
                    "unknown",
                ),
                "similarity_score": score,
                "features": features,
                "pattern_scores": {
                    key: round(
                        safe_float(
                            value["score"],
                            0.0,
                        ),
                        1,
                    )
                    for key, value
                    in pattern_results.items()
                },
            }

            return AgentDecision(
                self.agent_id,
                self.agent_name,
                score,
                0.76,
                self.severity(score),
                reasons,
                evidence,
                recommended_actions,
                self.now(),
            )

        reasons = list(
            result.get(
                "reasons",
                [],
            )
        )

        reasons.insert(
            0,
            metadata["description"],
        )

        confidence = min(
            0.96,
            0.62 + score / 250.0,
        )

        evidence = {
            "matched_pattern": matched_pattern,
            "similar_incident_id": (
                metadata["incident_id"]
            ),
            "scenario_context": read_value(
                state,
                "scenario",
                "unknown",
            ),
            "similarity_score": score,
            "features": features,
            "pattern_scores": {
                key: round(
                    safe_float(
                        value["score"],
                        0.0,
                    ),
                    1,
                )
                for key, value
                in pattern_results.items()
            },
        }

        recommended_actions = list(
            dict.fromkeys(
                [
                    metadata[
                        "recommended_action"
                    ],
                    *result.get(
                        "actions",
                        [],
                    ),
                ]
            )
        )

        return AgentDecision(
            self.agent_id,
            self.agent_name,
            score,
            round(confidence, 2),
            self.severity(score),
            reasons,
            evidence,
            recommended_actions,
            self.now(),
        )

    # =====================================================
    # Feature extraction
    # =====================================================

    def _extract_features(
        self,
        state: SimulationState,
    ) -> dict[str, Any]:
        sensors = list(
            read_value(
                state,
                "sensors",
                {},
            ).values()
        )

        equipment = list(
            read_value(
                state,
                "equipment",
                {},
            ).values()
        )

        permits = list(
            read_value(
                state,
                "permits",
                {},
            ).values()
        )

        workers = list(
            read_value(
                state,
                "workers",
                {},
            ).values()
        )

        vision = list(
            read_value(
                state,
                "vision",
                {},
            ).values()
        )

        max_gas_ratio = 0.0
        max_pressure_ratio = 0.0
        max_temperature_ratio = 0.0
        max_sensor_anomaly = 0.0
        minimum_oxygen = 100.0
        maximum_co = 0.0

        for sensor in sensors:
            sensor_type = str(
                read_value(
                    sensor,
                    "sensor_type",
                    "",
                )
            ).lower()

            value = safe_float(
                read_value(
                    sensor,
                    "value",
                    0.0,
                )
            )

            safe_max = read_value(
                sensor,
                "safe_max",
                None,
            )

            anomaly = safe_float(
                read_value(
                    sensor,
                    "anomaly_score",
                    0.0,
                )
            )

            max_sensor_anomaly = max(
                max_sensor_anomaly,
                anomaly,
            )

            if (
                safe_max is not None
                and safe_float(
                    safe_max,
                    0.0,
                )
                > 0
            ):
                ratio = (
                    value
                    / safe_float(
                        safe_max,
                        1.0,
                    )
                )
            else:
                ratio = 0.0

            if sensor_type in {
                "methane",
                "ch4",
                "combustible_gas",
                "gas",
            }:
                max_gas_ratio = max(
                    max_gas_ratio,
                    ratio,
                )

            elif sensor_type in {
                "pressure",
            }:
                max_pressure_ratio = max(
                    max_pressure_ratio,
                    ratio,
                )

            elif sensor_type in {
                "temperature",
                "temp",
            }:
                max_temperature_ratio = max(
                    max_temperature_ratio,
                    ratio,
                )

            elif sensor_type in {
                "oxygen",
                "o2",
            }:
                minimum_oxygen = min(
                    minimum_oxygen,
                    value,
                )

            elif sensor_type in {
                "carbon_monoxide",
                "co",
            }:
                maximum_co = max(
                    maximum_co,
                    value,
                )

        max_fire_confidence = max(
            (
                safe_float(
                    read_value(
                        camera,
                        "fire_confidence",
                        0.0,
                    )
                )
                for camera in vision
            ),
            default=0.0,
        )

        max_smoke_confidence = max(
            (
                safe_float(
                    read_value(
                        camera,
                        "smoke_confidence",
                        0.0,
                    )
                )
                for camera in vision
            ),
            default=0.0,
        )

        exposed_workers = sum(
            bool(
                read_value(
                    worker,
                    "exposed",
                    False,
                )
            )
            for worker in workers
        )

        evacuating_workers = sum(
            str(
                read_value(
                    worker,
                    "evacuation_status",
                    "",
                )
            ).upper()
            in {
                "EXPOSED",
                "EVACUATING",
            }
            for worker in workers
        )

        active_hot_work_permits = sum(
            (
                str(
                    read_value(
                        permit,
                        "permit_type",
                        read_value(
                            permit,
                            "type",
                            "",
                        ),
                    )
                ).upper()
                in {
                    "HOT_WORK",
                    "HOT-WORK",
                }
                and str(
                    read_value(
                        permit,
                        "status",
                        "",
                    )
                ).upper()
                == "ACTIVE"
            )
            for permit in permits
        )

        active_confined_space_permits = sum(
            (
                str(
                    read_value(
                        permit,
                        "permit_type",
                        read_value(
                            permit,
                            "type",
                            "",
                        ),
                    )
                ).upper()
                in {
                    "CONFINED_SPACE",
                    "CONFINED-SPACE",
                }
                and str(
                    read_value(
                        permit,
                        "status",
                        "",
                    )
                ).upper()
                == "ACTIVE"
            )
            for permit in permits
        )

        maintenance_overdue_count = sum(
            bool(
                read_value(
                    item,
                    "maintenance_overdue",
                    False,
                )
            )
            for item in equipment
        )

        isolated_equipment_count = sum(
            bool(
                read_value(
                    item,
                    "isolated",
                    False,
                )
            )
            for item in equipment
        )

        safe_shutdown_count = sum(
            str(
                read_value(
                    item,
                    "operating_state",
                    "",
                )
            ).upper()
            == "SAFE_SHUTDOWN"
            for item in equipment
        )

        max_failure_probability = max(
            (
                safe_float(
                    read_value(
                        item,
                        "failure_probability",
                        0.0,
                    )
                )
                for item in equipment
            ),
            default=0.0,
        )

        max_vibration = max(
            (
                safe_float(
                    read_value(
                        item,
                        "vibration",
                        0.0,
                    )
                )
                for item in equipment
            ),
            default=0.0,
        )

        emergency = read_value(
            state,
            "emergency",
            {},
        )

        return {
            "max_gas_ratio": round(
                max_gas_ratio,
                3,
            ),
            "max_pressure_ratio": round(
                max_pressure_ratio,
                3,
            ),
            "max_temperature_ratio": round(
                max_temperature_ratio,
                3,
            ),
            "max_sensor_anomaly": round(
                max_sensor_anomaly,
                3,
            ),
            "minimum_oxygen": (
                None
                if minimum_oxygen == 100.0
                else round(
                    minimum_oxygen,
                    3,
                )
            ),
            "maximum_co": round(
                maximum_co,
                3,
            ),
            "max_fire_confidence": round(
                max_fire_confidence,
                3,
            ),
            "max_smoke_confidence": round(
                max_smoke_confidence,
                3,
            ),
            "exposed_workers": exposed_workers,
            "evacuating_workers": (
                evacuating_workers
            ),
            "active_hot_work_permits": (
                active_hot_work_permits
            ),
            "active_confined_space_permits": (
                active_confined_space_permits
            ),
            "maintenance_overdue_count": (
                maintenance_overdue_count
            ),
            "isolated_equipment_count": (
                isolated_equipment_count
            ),
            "safe_shutdown_count": (
                safe_shutdown_count
            ),
            "max_failure_probability": round(
                max_failure_probability,
                3,
            ),
            "max_vibration": round(
                max_vibration,
                3,
            ),
            "mitigation_started": bool(
                read_value(
                    emergency,
                    "mitigation_started",
                    False,
                )
            ),
            "worker_accounting_confirmed": bool(
                read_value(
                    emergency,
                    "worker_accounting_confirmed",
                    False,
                )
            ),
            "equipment_isolated": bool(
                read_value(
                    emergency,
                    "equipment_isolated",
                    False,
                )
            ),
        }

    # =====================================================
    # Pattern scoring
    # =====================================================

    def _score_gas_hot_work(
        self,
        state: SimulationState,
        f: dict[str, Any],
    ) -> dict[str, Any]:
        score = 0.0
        reasons: list[str] = []
        actions: list[str] = []

        gas_ratio = safe_float(
            f["max_gas_ratio"],
            0.0,
        )

        if gas_ratio >= 1.5:
            score += 45
            reasons.append(
                "Combustible gas is far above its safe limit."
            )
        elif gas_ratio >= 1.0:
            score += 32
            reasons.append(
                "Combustible gas exceeds its safe limit."
            )
        elif gas_ratio >= 0.75:
            score += 15

        if f["active_hot_work_permits"] > 0:
            score += 25
            reasons.append(
                "Hot-work activity is active while gas risk exists."
            )
            actions.append(
                "Suspend active hot-work permits."
            )

        if f["exposed_workers"] > 0:
            score += 15
            reasons.append(
                "Workers remain exposed in the affected area."
            )

        if (
            gas_ratio >= 1.0
            and safe_float(
                f["max_temperature_ratio"],
                0.0,
            )
            >= 1.0
        ):
            score += 15
            reasons.append(
                "Gas and elevated temperature create ignition potential."
            )

        return {
            "score": clamp(score),
            "reasons": reasons,
            "actions": actions,
        }

    def _score_confined_space(
        self,
        state: SimulationState,
        f: dict[str, Any],
    ) -> dict[str, Any]:
        score = 0.0
        reasons: list[str] = []
        actions: list[str] = []

        oxygen = f["minimum_oxygen"]

        if oxygen is not None:
            oxygen_value = safe_float(
                oxygen,
                20.9,
            )

            if oxygen_value < 18.0:
                score += 50
                reasons.append(
                    "Oxygen concentration is dangerously low."
                )
            elif oxygen_value < 19.5:
                score += 35
                reasons.append(
                    "Oxygen concentration is below the safe minimum."
                )
            elif oxygen_value < 20.0:
                score += 12

        co_value = safe_float(
            f["maximum_co"],
            0.0,
        )

        if co_value >= 50:
            score += 30
            reasons.append(
                "Carbon monoxide concentration is hazardous."
            )
        elif co_value >= 25:
            score += 15

        if f["active_confined_space_permits"] > 0:
            score += 15
            reasons.append(
                "A confined-space permit remains active."
            )

        if f["exposed_workers"] > 0:
            score += 20
            reasons.append(
                "Workers remain exposed in a confined-space zone."
            )
            actions.append(
                "Evacuate and account for confined-space workers."
            )

        return {
            "score": clamp(score),
            "reasons": reasons,
            "actions": actions,
        }

    def _score_boiler_pressure(
        self,
        state: SimulationState,
        f: dict[str, Any],
    ) -> dict[str, Any]:
        score = 0.0
        reasons: list[str] = []
        actions: list[str] = []

        pressure_ratio = safe_float(
            f["max_pressure_ratio"],
            0.0,
        )

        if pressure_ratio >= 1.5:
            score += 55
            reasons.append(
                "Pressure is far above the configured safe limit."
            )
        elif pressure_ratio >= 1.15:
            score += 40
            reasons.append(
                "Pressure significantly exceeds the safe limit."
            )
        elif pressure_ratio >= 1.0:
            score += 28
            reasons.append(
                "Pressure exceeds the configured safe limit."
            )

        if f["maintenance_overdue_count"] > 0:
            score += 15
            reasons.append(
                "Overdue maintenance increases pressure-event similarity."
            )

        failure_probability = safe_float(
            f["max_failure_probability"],
            0.0,
        )

        if failure_probability >= 0.7:
            score += 25
            reasons.append(
                "Equipment failure probability is high."
            )
        elif failure_probability >= 0.4:
            score += 12

        # Successful isolation lowers historical similarity,
        # but it never hides a physically unsafe pressure.
        if (
            f["equipment_isolated"]
            and pressure_ratio < 1.0
        ):
            score -= 20

        return {
            "score": clamp(score),
            "reasons": reasons,
            "actions": actions,
        }

    def _score_fire_smoke(
        self,
        state: SimulationState,
        f: dict[str, Any],
    ) -> dict[str, Any]:
        score = 0.0
        reasons: list[str] = []
        actions: list[str] = []

        fire = safe_float(
            f["max_fire_confidence"],
            0.0,
        )
        smoke = safe_float(
            f["max_smoke_confidence"],
            0.0,
        )

        if fire >= 0.80:
            score += 55
            reasons.append(
                "Vision systems strongly confirm active fire."
            )
        elif fire >= 0.50:
            score += 40
            reasons.append(
                "Vision systems indicate probable fire."
            )
        elif fire >= 0.20:
            score += 20

        if smoke >= 0.80:
            score += 30
            reasons.append(
                "Heavy smoke is confirmed by vision systems."
            )
        elif smoke >= 0.50:
            score += 20
            reasons.append(
                "Smoke is confirmed by vision systems."
            )
        elif smoke >= 0.20:
            score += 10

        if f["exposed_workers"] > 0:
            score += 15
            reasons.append(
                "Workers remain exposed near the visual hazard."
            )
            actions.append(
                "Continue evacuation until worker accounting is complete."
            )

        if (
            fire < 0.10
            and smoke < 0.10
            and f["worker_accounting_confirmed"]
        ):
            score -= 25

        return {
            "score": clamp(score),
            "reasons": reasons,
            "actions": actions,
        }

    def _score_shift_handover(
        self,
        state: SimulationState,
        f: dict[str, Any],
    ) -> dict[str, Any]:
        score = 0.0
        reasons: list[str] = []
        actions: list[str] = []

        scenario = str(
            read_value(
                state,
                "scenario",
                "",
            )
        ).lower()

        if scenario == "shift_handover":
            # Scenario context contributes only a small prior.
            # Current unsafe conditions must still exist for
            # the pattern to become high risk.
            score += 8

        if f["maintenance_overdue_count"] > 0:
            score += 18
            reasons.append(
                "Overdue maintenance increases unsafe-restart similarity."
            )

        if f["active_hot_work_permits"] > 0:
            score += 12
            reasons.append(
                "Active work permits increase handover risk."
            )

        if (
            f["isolated_equipment_count"] > 0
            and not f["equipment_isolated"]
        ):
            score += 20
            reasons.append(
                "Equipment isolation state is inconsistent."
            )

        if safe_float(
            f["max_sensor_anomaly"],
            0.0,
        ) >= 0.7:
            score += 25
            reasons.append(
                "Strong sensor anomalies remain during handover."
            )
        elif safe_float(
            f["max_sensor_anomaly"],
            0.0,
        ) >= 0.4:
            score += 12

        if (
            f["safe_shutdown_count"] > 0
            and f["worker_accounting_confirmed"]
        ):
            score -= 15

        return {
            "score": clamp(score),
            "reasons": reasons,
            "actions": actions,
        }
