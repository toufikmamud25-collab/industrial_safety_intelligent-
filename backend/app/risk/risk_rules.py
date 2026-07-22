from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class CompoundRiskContext:
    zones: dict[str, Any]
    sensors: dict[str, Any]
    equipment: dict[str, Any]
    permits: dict[str, Any]
    workers: dict[str, Any]
    vision: dict[str, Any]
    agent_decisions: list[Any]


@dataclass
class CompoundRuleResult:
    rule_id: str
    matched: bool
    risk_type: str
    score: float
    confidence: float
    severity: str
    affected_zones: list[str]
    contributing_signals: list[str]
    reasons: list[str]
    recommended_actions: list[str]
    metadata: dict[str, Any] = field(
        default_factory=dict
    )


@dataclass
class CompoundRiskRule:
    rule_id: str
    name: str
    evaluator: Callable[
        [CompoundRiskContext],
        CompoundRuleResult,
    ]


def read_value(
    obj: Any,
    key: str,
    default: Any = None,
) -> Any:
    if obj is None:
        return default

    if isinstance(obj, dict):
        return obj.get(
            key,
            default,
        )

    return getattr(
        obj,
        key,
        default,
    )


def safe_float(
    value: Any,
    default: float = 0.0,
) -> float:
    try:
        return float(value)
    except (
        TypeError,
        ValueError,
    ):
        return default


def normalize_status(
    value: Any,
) -> str:
    return str(
        value or ""
    ).strip().upper()


def sensors_in_zone(
    context: CompoundRiskContext,
    zone_id: str,
) -> list[Any]:
    return [
        sensor
        for sensor in context.sensors.values()
        if read_value(
            sensor,
            "zone_id",
        )
        == zone_id
    ]


def equipment_in_zone(
    context: CompoundRiskContext,
    zone_id: str,
) -> list[Any]:
    return [
        item
        for item in context.equipment.values()
        if read_value(
            item,
            "zone_id",
        )
        == zone_id
    ]


def workers_in_zone(
    context: CompoundRiskContext,
    zone_id: str,
) -> list[Any]:
    return [
        worker
        for worker in context.workers.values()
        if read_value(
            worker,
            "zone_id",
        )
        == zone_id
    ]


def active_permits_in_zone(
    context: CompoundRiskContext,
    zone_id: str,
) -> list[Any]:
    return [
        permit
        for permit in context.permits.values()
        if (
            read_value(
                permit,
                "zone_id",
            )
            == zone_id
            and normalize_status(
                read_value(
                    permit,
                    "status",
                )
            )
            == "ACTIVE"
        )
    ]


def vision_in_zone(
    context: CompoundRiskContext,
    zone_id: str,
) -> list[Any]:
    return [
        camera
        for camera in context.vision.values()
        if read_value(
            camera,
            "zone_id",
        )
        == zone_id
    ]


def methane_level(
    sensor: Any,
) -> float:
    sensor_type = normalize_status(
        read_value(
            sensor,
            "sensor_type",
        )
    )

    if sensor_type not in {
        "METHANE",
        "CH4",
        "COMBUSTIBLE_GAS",
    }:
        return 0.0

    return safe_float(
        read_value(
            sensor,
            "value",
        )
    )


def evaluate_gas_hot_work(
    context: CompoundRiskContext,
) -> CompoundRuleResult:
    affected_zones: list[str] = []
    signals: list[str] = []
    reasons: list[str] = []
    actions: list[str] = []

    maximum_score = 0.0
    confidence = 0.0

    zone_ids = set(context.zones.keys())

    for sensor in context.sensors.values():
        zone_id = read_value(
            sensor,
            "zone_id",
        )

        if zone_id:
            zone_ids.add(zone_id)

    for zone_id in zone_ids:
        zone_sensors = sensors_in_zone(
            context,
            zone_id,
        )

        gas_sensors = [
            sensor
            for sensor in zone_sensors
            if methane_level(sensor) > 0
        ]

        if not gas_sensors:
            continue

        max_gas = max(
            methane_level(sensor)
            for sensor in gas_sensors
        )

        increasing = any(
            normalize_status(
                read_value(
                    sensor,
                    "trend",
                )
            )
            == "INCREASING"
            for sensor in gas_sensors
        )

        anomaly_score = max(
            (
                safe_float(
                    read_value(
                        sensor,
                        "anomaly_score",
                    )
                )
                for sensor in gas_sensors
            ),
            default=0.0,
        )

        permits = active_permits_in_zone(
            context,
            zone_id,
        )

        hot_work = any(
            normalize_status(
                read_value(
                    permit,
                    "permit_type",
                )
            )
            in {
                "HOT_WORK",
                "WELDING",
                "CUTTING",
            }
            for permit in permits
        )

        cameras = vision_in_zone(
            context,
            zone_id,
        )

        fire_confidence = max(
            (
                safe_float(
                    read_value(
                        camera,
                        "fire_confidence",
                    )
                )
                for camera in cameras
            ),
            default=0.0,
        )

        smoke_confidence = max(
            (
                safe_float(
                    read_value(
                        camera,
                        "smoke_confidence",
                    )
                )
                for camera in cameras
            ),
            default=0.0,
        )

        zone_score = 0.0

        if max_gas >= 0.35:
            zone_score += 30
            signals.append(
                f"{zone_id}:combustible_gas_present"
            )

        if increasing:
            zone_score += 15
            signals.append(
                f"{zone_id}:gas_increasing"
            )

        if anomaly_score >= 0.6:
            zone_score += 10
            signals.append(
                f"{zone_id}:gas_anomaly"
            )

        if hot_work:
            zone_score += 28
            signals.append(
                f"{zone_id}:active_hot_work"
            )

        if fire_confidence >= 0.35:
            zone_score += 25
            signals.append(
                f"{zone_id}:visual_fire_signal"
            )

        if smoke_confidence >= 0.35:
            zone_score += 12
            signals.append(
                f"{zone_id}:visual_smoke_signal"
            )

        if max_gas >= 0.35 and hot_work:
            zone_score += 22

            reasons.append(
                f"Combustible gas and an active "
                f"hot-work permit coexist in "
                f"{zone_id}."
            )

        if (
            max_gas >= 0.35
            and fire_confidence >= 0.35
        ):
            zone_score += 20

            reasons.append(
                f"Gas accumulation and visual fire "
                f"evidence were correlated in "
                f"{zone_id}."
            )

        if zone_score >= 45:
            affected_zones.append(zone_id)

            maximum_score = max(
                maximum_score,
                min(100.0, zone_score),
            )

            confidence = max(
                confidence,
                min(
                    0.99,
                    0.55
                    + anomaly_score * 0.20
                    + fire_confidence * 0.20
                    + (
                        0.10
                        if hot_work
                        else 0.0
                    ),
                ),
            )

    matched = bool(affected_zones)

    if matched:
        actions = [
            "suspend_hot_work",
            "isolate_gas_supply",
            "increase_ventilation",
            "trigger_zone_alarm",
            "start_worker_evacuation",
            "activate_fire_suppression_if_confirmed",
            "create_emergency_incident",
        ]

    severity = (
        "EMERGENCY"
        if maximum_score >= 85
        else "CRITICAL"
        if maximum_score >= 70
        else "HIGH"
        if maximum_score >= 45
        else "NORMAL"
    )

    return CompoundRuleResult(
        rule_id="CR-GAS-HOT-WORK-001",
        matched=matched,
        risk_type="gas_ignition_chain",
        score=round(
            maximum_score,
            2,
        ),
        confidence=round(
            confidence,
            3,
        ),
        severity=severity,
        affected_zones=sorted(
            set(affected_zones)
        ),
        contributing_signals=sorted(
            set(signals)
        ),
        reasons=reasons,
        recommended_actions=actions,
    )


def evaluate_safe_individually_dangerous_collectively(
    context: CompoundRiskContext,
) -> CompoundRuleResult:
    """
    Detects a condition where individual readings may
    remain inside their limits, but multiple weakening
    trends indicate plant-level instability.
    """

    affected_zones: set[str] = set()
    signals: list[str] = []
    reasons: list[str] = []

    trend_points = 0.0
    confidence_values: list[float] = []

    for sensor in context.sensors.values():
        zone_id = str(
            read_value(
                sensor,
                "zone_id",
                "UNKNOWN",
            )
        )

        value = safe_float(
            read_value(
                sensor,
                "value",
            )
        )

        safe_min = read_value(
            sensor,
            "safe_min",
        )

        safe_max = read_value(
            sensor,
            "safe_max",
        )

        trend = normalize_status(
            read_value(
                sensor,
                "trend",
            )
        )

        rate = abs(
            safe_float(
                read_value(
                    sensor,
                    "rate_of_change",
                )
            )
        )

        anomaly = safe_float(
            read_value(
                sensor,
                "anomaly_score",
            )
        )

        confidence_values.append(
            safe_float(
                read_value(
                    sensor,
                    "confidence",
                    0.7,
                )
            )
        )

        currently_safe = True

        if safe_min is not None:
            currently_safe = (
                currently_safe
                and value >= safe_float(
                    safe_min
                )
            )

        if safe_max is not None:
            currently_safe = (
                currently_safe
                and value <= safe_float(
                    safe_max
                )
            )

        if not currently_safe:
            continue

        if trend in {
            "INCREASING",
            "DECREASING",
        } and rate > 0:
            trend_points += min(
                8.0,
                2.0 + rate * 2.0,
            )

            affected_zones.add(zone_id)

            signals.append(
                f"{zone_id}:"
                f"{read_value(sensor, 'sensor_type', 'sensor')}"
                f"_trending_{trend.lower()}"
            )

        if anomaly >= 0.25:
            trend_points += min(
                8.0,
                anomaly * 8.0,
            )

            affected_zones.add(zone_id)

            signals.append(
                f"{zone_id}:subthreshold_anomaly"
            )

    degraded_equipment = 0

    for item in context.equipment.values():
        zone_id = str(
            read_value(
                item,
                "zone_id",
                "UNKNOWN",
            )
        )

        health = safe_float(
            read_value(
                item,
                "health",
                read_value(
                    item,
                    "health_score",
                    100,
                ),
            ),
            100,
        )

        failure_probability = safe_float(
            read_value(
                item,
                "failure_probability",
            )
        )

        operating_state = normalize_status(
            read_value(
                item,
                "operating_state",
            )
        )

        individually_critical = (
            health < 60
            or failure_probability >= 0.65
        )

        if individually_critical:
            continue

        if (
            health < 82
            or failure_probability >= 0.20
        ):
            degraded_equipment += 1
            trend_points += 7

            affected_zones.add(zone_id)

            signals.append(
                f"{zone_id}:equipment_degradation"
            )

        if operating_state in {
            "DEGRADED",
            "UNSTABLE",
            "WARNING",
        }:
            trend_points += 8

            affected_zones.add(zone_id)

            signals.append(
                f"{zone_id}:unstable_operating_state"
            )

    distinct_zones = len(
        {
            zone
            for zone in affected_zones
            if zone != "UNKNOWN"
        }
    )

    if distinct_zones >= 3:
        trend_points += distinct_zones * 4

        reasons.append(
            f"Subthreshold degradation is occurring "
            f"across {distinct_zones} plant zones."
        )

    if degraded_equipment >= 2:
        trend_points += degraded_equipment * 3

        reasons.append(
            f"{degraded_equipment} equipment assets "
            f"show simultaneous non-critical degradation."
        )

    matched = (
        distinct_zones >= 3
        and trend_points >= 40
    )

    score = min(
        100.0,
        trend_points,
    )

    confidence = (
        sum(confidence_values)
        / len(confidence_values)
        if confidence_values
        else 0.7
    )

    if matched:
        reasons.append(
            "No single signal necessarily indicates an "
            "emergency, but their combined trends create "
            "a plant-wide instability pattern."
        )

    severity = (
        "EMERGENCY"
        if score >= 88
        else "CRITICAL"
        if score >= 72
        else "HIGH"
        if score >= 40
        else "NORMAL"
    )

    return CompoundRuleResult(
        rule_id="CR-SUBTHRESHOLD-CASCADE-001",
        matched=matched,
        risk_type="subthreshold_cascading_failure",
        score=round(
            score,
            2,
        ),
        confidence=round(
            min(0.98, confidence),
            3,
        ),
        severity=severity,
        affected_zones=sorted(
            affected_zones
        ),
        contributing_signals=sorted(
            set(signals)
        ),
        reasons=reasons,
        recommended_actions=(
            [
                "reduce_plant_load",
                "place_degraded_equipment_in_safe_mode",
                "increase_monitoring_frequency",
                "inspect_shared_utilities",
                "prepare_controlled_shutdown",
                "notify_emergency_commander",
            ]
            if matched
            else []
        ),
        metadata={
            "distinct_zones": distinct_zones,
            "degraded_equipment": degraded_equipment,
            "compound_points": round(
                trend_points,
                2,
            ),
        },
    )


def evaluate_multi_zone_high_risk(
    context: CompoundRiskContext,
) -> CompoundRuleResult:
    high_risk_zones: list[str] = []
    reasons: list[str] = []
    signals: list[str] = []

    for zone_id, zone in context.zones.items():
        score = safe_float(
            read_value(
                zone,
                "risk_score",
            )
        )

        severity = normalize_status(
            read_value(
                zone,
                "severity",
            )
        )

        alarm_active = bool(
            read_value(
                zone,
                "alarm_active",
                False,
            )
        )

        if (
            score >= 55
            or severity
            in {
                "HIGH",
                "CRITICAL",
                "EMERGENCY",
            }
            or alarm_active
        ):
            high_risk_zones.append(zone_id)

            signals.append(
                f"{zone_id}:zone_risk_{round(score, 1)}"
            )

    count = len(high_risk_zones)

    matched = count >= 2

    score = min(
        100.0,
        45.0 + count * 14.0,
    ) if matched else 0.0

    if matched:
        reasons.append(
            f"{count} zones are simultaneously in a "
            f"high-risk or alarm state."
        )

    severity = (
        "EMERGENCY"
        if count >= 4
        else "CRITICAL"
        if count >= 3
        else "HIGH"
        if count >= 2
        else "NORMAL"
    )

    return CompoundRuleResult(
        rule_id="CR-MULTI-ZONE-001",
        matched=matched,
        risk_type="simultaneous_multi_zone_incident",
        score=round(
            score,
            2,
        ),
        confidence=(
            0.88
            if matched
            else 0.0
        ),
        severity=severity,
        affected_zones=high_risk_zones,
        contributing_signals=signals,
        reasons=reasons,
        recommended_actions=(
            [
                "declare_plant_level_alert",
                "isolate_affected_zones",
                "evaluate_full_plant_shutdown",
                "start_cross_zone_evacuation",
                "activate_emergency_command",
            ]
            if matched
            else []
        ),
    )


COMPOUND_RISK_RULES = [
    CompoundRiskRule(
        rule_id="CR-GAS-HOT-WORK-001",
        name="Gas and hot-work ignition chain",
        evaluator=evaluate_gas_hot_work,
    ),
    CompoundRiskRule(
        rule_id="CR-SUBTHRESHOLD-CASCADE-001",
        name=(
            "Individually safe but collectively "
            "dangerous plant condition"
        ),
        evaluator=(
            evaluate_safe_individually_dangerous_collectively
        ),
    ),
    CompoundRiskRule(
        rule_id="CR-MULTI-ZONE-001",
        name="Simultaneous multi-zone risk",
        evaluator=evaluate_multi_zone_high_risk,
    ),
]