from __future__ import annotations
import asyncio
import logging
import math
import random
import traceback
from datetime import datetime, timezone
from typing import Any

from app.agents.coordinator import coordinator
from app.risk.compound_engine import compound_risk_engine
from app.simulation.events import SimulationEvent
from app.simulation.factory import create_initial_state
from app.simulation.generators import (
    move_workers_logically,
    record_sensor_history,
    update_normal_correlations,
)
from app.simulation.scenarios import SCENARIOS
from app.websocket.events import EventEnvelope
from app.websocket.manager import manager

logger = logging.getLogger(__name__)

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


def write_value(
    obj: Any,
    key: str,
    value: Any,
) -> None:
    if isinstance(obj, dict):
        obj[key] = value
    else:
        setattr(obj, key, value)


def safe_float(
    value: Any,
    default: float = 0.0,
) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


class SimulationEngine:
    def __init__(self) -> None:
        self.state = create_initial_state()

        # Hackathon/demo defaults: emergencies execute automatically.
        self.state.auto_response = True
        self.state.human_approval_mode = False

        self._task: asyncio.Task | None = None
        self._lock = asyncio.Lock()

        self._rng = random.Random(
            self.state.seed
        )

        self.tick_interval = 1.0

        # Prevents timeline messages from being added
        # repeatedly on every tick.
        self._last_response_state: str | None = None
        self._last_compound_assessment_id: str | None = None

        # Always start the application in a safe normal state.
        self._force_normal_state()

    def _force_normal_state(self) -> None:
        """Force an authoritative safe baseline for startup/reset."""
        state = self.state

        state.scenario = "normal_operation"
        state.stage = "NORMAL"
        state.severity = "NORMAL"
        state.plant_risk = 5
        state.active_incident_id = None
        state.running = True
        state.auto_response = True
        state.human_approval_mode = False

        # Remove stale emergency-era values that can keep the
        # frontend banner/cards in EMERGENCY after a restart.
        state.emergency.clear()
        state.emergency.update(
            {
                "response_state": "STANDBY",
                "team_status": "STANDBY",
                "status": "SAFE",
                "incident_id": None,
                "active_incident_id": None,
                "workers_exposed": 0,
                "workers_evacuated": 0,
                "missing_workers": 0,
                "evacuation_started": False,
                "worker_accounting_confirmed": True,
                "permit_suspended": False,
                "equipment_isolated": False,
                "mitigation_started": False,
                "fire_suppression_active": False,
                "ventilation_active": False,
                "gas_supply_isolated": False,
                "recovery_progress": 0,
                "current_risk_score": 5,
                "resolved": True,
            }
        )

        for zone in state.zones.values():
            write_value(zone, "risk_score", 5.0)
            write_value(zone, "severity", "NORMAL")
            write_value(zone, "alarm_active", False)
            write_value(zone, "gas_cloud_radius", 0.0)
            write_value(zone, "smoke_level", 0.0)

        for worker in state.workers.values():
            write_value(worker, "exposed", False)
            write_value(worker, "evacuation_status", "SAFE")

        for camera in state.vision.values():
            write_value(camera, "fire_confidence", 0.0)
            write_value(camera, "smoke_confidence", 0.0)

        self._last_response_state = "STANDBY"
        self._last_compound_assessment_id = None

    # =====================================================
    # Background simulation control
    # =====================================================

    async def start_background(self) -> None:
        """
        Start the background simulation loop.

        If the previous task crashed or was cancelled,
        create a new task.
        """

        if (
            self._task is not None
            and not self._task.done()
        ):
            return

        if self._task is not None:
            try:
                previous_exception = (
                    self._task.exception()
                )

                if previous_exception:
                    logger.error(
                        "Previous simulation task failed: %r",
                        previous_exception,
                    )

            except (
                asyncio.CancelledError,
                asyncio.InvalidStateError,
            ):
                pass

        self._task = asyncio.create_task(
            self._run(),
            name="plant-simulation",
        )

        logger.info(
            "Simulation background task created"
        )
        
    async def ensure_background_running(
        self,
    ) -> None:
        """
        Ensure that the background simulation loop exists
        and has not stopped because of an exception.
        """

        if self._task is None:
            await self.start_background()
            return

        if self._task.done():
            try:
                previous_exception = (
                    self._task.exception()
                )

                if previous_exception:
                    logger.error(
                        "Restarting crashed simulation task: %r",
                        previous_exception,
                    )

            except (
                asyncio.CancelledError,
                asyncio.InvalidStateError,
            ):
                pass

            self._task = None

            await self.start_background()    

    async def stop_background(self) -> None:
        if self._task is None:
            return

        if not self._task.done():
            self._task.cancel()

        try:
            await self._task

        except asyncio.CancelledError:
            pass

        except Exception:
            logger.exception(
                "Simulation task stopped with an error"
            )

        finally:
            self._task = None

        logger.info(
            "Simulation background task stopped"
        )

    async def _run(self) -> None:
        """
        Continuously advance the simulation.

        A single failed step must not permanently stop
        the simulation background task.
        """

        logger.info(
            "Simulation background loop started"
        )

        while True:
            try:
                effective_speed = max(
                    0.5,
                    safe_float(
                        self.state.speed,
                        1.0,
                    ),
                )

                delay = max(
                    0.1,
                    self.tick_interval
                    / effective_speed,
                )

                await asyncio.sleep(delay)

                if self.state.running:
                    await self.step()

            except asyncio.CancelledError:
                logger.info(
                    "Simulation background loop cancelled"
                )
                raise

            except Exception as exc:
                logger.error(
                    "Simulation step failed: %s\n%s",
                    exc,
                    traceback.format_exc(),
                )

                try:
                    self.timeline(
                        message=(
                            "Simulation step failed, but "
                            "the simulation loop continued: "
                            f"{type(exc).__name__}: {exc}"
                        ),
                        severity="HIGH",
                        event_type="simulation_error",
                    )

                except Exception:
                    logger.exception(
                        "Failed to store simulation error"
                    )

                # Avoid a very fast repeated failure loop.
                await asyncio.sleep(1.0)

    # =====================================================
    # Timeline
    # =====================================================

    def timeline(
        self,
        message: str,
        severity: str = "NORMAL",
        event_type: str = (
            "incident_timeline_update"
        ),
    ) -> dict[str, Any]:
        item = {
            "tick": self.state.tick,
            "simulation_time": (
                self.state
                .simulation_time_seconds
            ),
            "timestamp": now_iso(),
            "severity": severity,
            "message": message,
            "event_type": event_type,
        }

        self.state.timeline.append(item)

        self.state.timeline = (
            self.state.timeline[-200:]
        )

        return item

    def _set_response_state(
        self,
        response_state: str,
        message: str | None = None,
        severity: str = "HIGH",
    ) -> None:
        emergency = self.state.emergency

        emergency["response_state"] = (
            response_state
        )

        if (
            self._last_response_state
            == response_state
        ):
            return

        self._last_response_state = (
            response_state
        )

        if message:
            self.timeline(
                message,
                severity,
            )

    # =====================================================
    # Configure and reset
    # =====================================================

    async def configure(
        self,
        scenario: str,
        seed: int | None = None,
    ) -> dict[str, Any]:
        if scenario not in SCENARIOS:
            raise ValueError(
                f"Unknown scenario: {scenario}"
            )

        await self.ensure_background_running()

        previous_speed = safe_float(
            read_value(
                self.state,
                "speed",
                1.0,
            ),
            1.0,
        )

        selected_seed = (
            seed
            if seed is not None
            else self.state.seed
        )

        self.state = create_initial_state(
            selected_seed
        )

        self.state.scenario = scenario
        self.state.running = True

        # Always enable automatic emergency execution after
        # starting or resetting a scenario.
        self.state.auto_response = True
        self.state.human_approval_mode = False

        self.state.speed = previous_speed

        self.state.stage = (
            "NORMAL"
            if scenario == "normal_operation"
            else "DEVELOPING"
        )

        self._rng = random.Random(
            self.state.seed
        )

        self._last_response_state = None
        self._last_compound_assessment_id = None

        if scenario == "normal_operation":
            self._force_normal_state()
            self.state.speed = previous_speed

        severity = (
            "NORMAL"
            if scenario == "normal_operation"
            else "CAUTION"
        )

        timeline_item = self.timeline(
            f"Scenario started: {scenario}",
            severity,
        )

        await self._broadcast(
            event_type="incident_timeline_update",
            payload=timeline_item,
            severity=severity,
        )

        return self.state.snapshot()

    async def reset(self) -> dict[str, Any]:
        current_seed = self.state.seed

        result = await self.configure(
            scenario="normal_operation",
            seed=current_seed,
        )

        self.state.running = True
        self.state.auto_response = True
        self.state.human_approval_mode = False

        await self.ensure_background_running()

        return result

    # =====================================================
    # Main simulation step
    # =====================================================

    async def step(self) -> dict[str, Any]:
        async with self._lock:
            state = self.state

            state.tick += 1
            state.simulation_time_seconds += 1

            # ---------------------------------------------
            # 1. Update normal process relationships
            # ---------------------------------------------

            update_normal_correlations(
                state,
                self._rng,
            )

            move_workers_logically(state)

            # ---------------------------------------------
            # 2. Apply the selected emergency scenario
            # ---------------------------------------------

            scenario_events = SCENARIOS[
                state.scenario
            ].apply(
                state,
                self._rng,
            )

            record_sensor_history(state)

            # ---------------------------------------------
            # 3. Existing individual-agent coordinator
            # ---------------------------------------------

            result = coordinator.evaluate(state)

            normal_assessment = dict(
                result["fusion"]
            )

            normal_assessment["agents"] = (
                result.get(
                    "agent_decisions",
                    [],
                )
            )

            # ---------------------------------------------
            # 4. Compound-risk evaluation
            # ---------------------------------------------

            compound_assessment = (
                compound_risk_engine.evaluate(
                    state.snapshot()
                )
            )

            # ---------------------------------------------
            # 5. Fuse normal and compound assessments
            # ---------------------------------------------

            assessment = (
                self._merge_risk_assessments(
                    normal_assessment,
                    compound_assessment,
                )
            )

            assessment["compound_risk"] = (
                compound_assessment
            )

            # ---------------------------------------------
            # 6. Store final assessment
            # ---------------------------------------------

            state.agent_decisions.append(
                assessment
            )

            state.agent_decisions = (
                state.agent_decisions[-100:]
            )

            state.plant_risk = assessment[
                "final_score"
            ]

            state.severity = assessment[
                "severity"
            ]

            # Human-readable lifecycle stage for the UI.
            if not state.active_incident_id:
                if state.severity == "NORMAL":
                    state.stage = (
                        "NORMAL"
                        if state.scenario == "normal_operation"
                        else "DEVELOPING"
                    )
                elif state.severity == "CAUTION":
                    state.stage = "DETECTED"
                elif state.severity == "HIGH":
                    state.stage = "VALIDATING"
                else:
                    state.stage = "INCIDENT_CONFIRMED"

            self._update_zone_risk(
                assessment
            )

            # ---------------------------------------------
            # 7. Create emergency automatically
            # ---------------------------------------------

            new_emergency = False

            emergency_required = (
                assessment.get(
                    "requires_emergency_response",
                    False,
                )
                or (
                    assessment["severity"]
                    in {
                        "CRITICAL",
                        "EMERGENCY",
                    }
                    and bool(
                        assessment.get(
                            "rules_triggered",
                            [],
                        )
                    )
                )
            )

            if (
                emergency_required
                and not state.active_incident_id
            ):
                self._trigger_emergency(
                    assessment
                )

                new_emergency = True

            # ---------------------------------------------
            # 8. Run staged automatic emergency response
            # ---------------------------------------------

            if state.active_incident_id:
                self._run_automatic_response(
                    assessment
                )

            # ---------------------------------------------
            # 9. Worker evacuation movement
            # ---------------------------------------------

            if state.emergency.get(
                "evacuation_started",
                False,
            ):
                self._evacuate()

            # ---------------------------------------------
            # 10. Closed-loop mitigation and recovery
            # ---------------------------------------------

            if state.active_incident_id:
                response_started_tick = int(
                    safe_float(
                        state.emergency.get(
                            "response_started_tick",
                            state.tick,
                        ),
                        state.tick,
                    )
                )
                response_elapsed_ticks = max(
                    0,
                    state.tick - response_started_tick,
                )

                state.emergency[
                    "response_elapsed_seconds"
                ] = round(
                    response_elapsed_ticks
                    / max(
                        0.5,
                        safe_float(state.speed, 1.0),
                    ),
                    1,
                )

                if state.emergency.get(
                    "mitigation_started",
                    False,
                ):
                    self._apply_auto_mitigation(
                        assessment
                    )

                # Do not evaluate recovery in the same tick
                # that the emergency is declared.
                if response_elapsed_ticks >= 24:
                    self._update_recovery_state(
                        assessment
                    )

            # ---------------------------------------------
            # 11. Generate events
            # ---------------------------------------------

            events = (
                self._incremental_events(
                    assessment
                )
                + scenario_events
            )

        # Broadcast outside the simulation lock.

        for event in events:
            await self._broadcast_event(
                event
            )

        if new_emergency:
            await self._broadcast(
                event_type=(
                    "emergency_triggered"
                ),
                payload={
                    "incident_id": (
                        state.active_incident_id
                    ),
                    "assessment": assessment,
                    "compound_risk": (
                        compound_assessment
                    ),
                    "emergency": (
                        state.emergency
                    ),
                },
                severity="EMERGENCY",
                zone_id=self._primary_zone(
                    assessment
                ),
                correlation_id=(
                    state.active_incident_id
                ),
            )

        return state.snapshot()

    # =====================================================
    # Risk fusion
    # =====================================================

    def _merge_risk_assessments(
        self,
        normal_assessment: dict[str, Any],
        compound_assessment: dict[
            str,
            Any,
        ],
    ) -> dict[str, Any]:
        merged = dict(normal_assessment)

        normal_score = safe_float(
            merged.get(
                "final_score",
                0,
            )
        )

        compound_score = safe_float(
            compound_assessment.get(
                "compound_risk_score",
                0,
            )
        )

        compound_detected = bool(
            compound_assessment.get(
                "compound_risk_detected",
                False,
            )
        )

        # Compound risk must not be hidden by averaging.
        # The highest score remains dominant, with a
        # supporting-risk bonus.
        if compound_detected:
            supporting_bonus = min(
                15.0,
                normal_score * 0.15,
            )

            final_score = min(
                100.0,
                max(
                    normal_score,
                    compound_score,
                    compound_score
                    + supporting_bonus,
                ),
            )
        else:
            final_score = normal_score

        normal_severity = str(
            merged.get(
                "severity",
                "NORMAL",
            )
        ).upper()

        compound_severity = str(
            compound_assessment.get(
                "severity",
                "NORMAL",
            )
        ).upper()

        severity = max(
            (
                normal_severity,
                compound_severity,
            ),
            key=lambda value: (
                SEVERITY_PRIORITY.get(
                    value,
                    0,
                )
            ),
        )

        existing_rules = list(
            merged.get(
                "rules_triggered",
                [],
            )
            or []
        )

        compound_rules = [
            rule.get(
                "rule_id",
                "UNKNOWN_COMPOUND_RULE",
            )
            for rule in (
                compound_assessment.get(
                    "matched_rules",
                    [],
                )
                or []
            )
            if isinstance(rule, dict)
        ]

        merged["rules_triggered"] = list(
            dict.fromkeys(
                existing_rules
                + compound_rules
            )
        )

        existing_reasons = list(
            merged.get(
                "reasons",
                [],
            )
            or []
        )

        compound_reasons = list(
            compound_assessment.get(
                "reasons",
                [],
            )
            or []
        )

        merged["reasons"] = list(
            dict.fromkeys(
                existing_reasons
                + compound_reasons
            )
        )

        existing_actions = list(
            merged.get(
                "recommended_actions",
                [],
            )
            or []
        )

        compound_actions = list(
            compound_assessment.get(
                "recommended_actions",
                [],
            )
            or []
        )

        merged[
            "recommended_actions"
        ] = list(
            dict.fromkeys(
                existing_actions
                + compound_actions
            )
        )

        merged["final_score"] = round(
            final_score,
            2,
        )

        merged["severity"] = severity

        merged[
            "compound_risk_detected"
        ] = compound_detected

        merged["compound_risk_score"] = (
            compound_score
        )

        merged[
            "requires_emergency_response"
        ] = bool(
            compound_assessment.get(
                "requires_emergency_response",
                False,
            )
            or severity
            in {
                "CRITICAL",
                "EMERGENCY",
            }
        )

        merged["affected_zones"] = list(
            dict.fromkeys(
                list(
                    merged.get(
                        "affected_zones",
                        [],
                    )
                    or []
                )
                + list(
                    compound_assessment.get(
                        "affected_zones",
                        [],
                    )
                    or []
                )
            )
        )

        merged["propagation_paths"] = (
            compound_assessment.get(
                "propagation_paths",
                [],
            )
            or []
        )

        calculation = merged.get(
            "calculation",
            {},
        )

        if not isinstance(
            calculation,
            dict,
        ):
            calculation = {
                "original": calculation
            }

        merged["calculation"] = {
            **calculation,
            "individual_agent_score": (
                normal_score
            ),
            "compound_risk_score": (
                compound_score
            ),
            "compound_detected": (
                compound_detected
            ),
            "merged_final_score": round(
                final_score,
                2,
            ),
        }

        return merged

    # =====================================================
    # Zone and propagation risk
    # =====================================================

    def _primary_zone(
        self,
        assessment: dict[str, Any],
    ) -> str:
        compound = assessment.get(
            "compound_risk",
            {},
        )

        if isinstance(compound, dict):
            affected_zones = (
                compound.get(
                    "affected_zones",
                    [],
                )
                or []
            )

            if affected_zones:
                return affected_zones[0]

        affected_zones = (
            assessment.get(
                "affected_zones",
                [],
            )
            or []
        )

        if affected_zones:
            return affected_zones[0]

        rules = assessment.get(
            "rules_triggered",
            [],
        )

        normalized_rules = [
            str(rule).upper()
            for rule in rules
        ]

        if any(
            "BOILER" in rule
            for rule in normalized_rules
        ):
            return "BOILER-01"

        if any(
            "CONFINED" in rule
            or "VESSEL" in rule
            for rule in normalized_rules
        ):
            return "VESSEL-01"

        if any(
            "GAS" in rule
            or "HOT-WORK" in rule
            or "HOT_WORK" in rule
            for rule in normalized_rules
        ):
            return "COKE-01"

        return "COKE-01"

    def _affected_zones(
        self,
        assessment: dict[str, Any],
    ) -> set[str]:
        zones: set[str] = set()

        compound = assessment.get(
            "compound_risk",
            {},
        )

        if isinstance(compound, dict):
            zones.update(
                compound.get(
                    "affected_zones",
                    [],
                )
                or []
            )

        zones.update(
            assessment.get(
                "affected_zones",
                [],
            )
            or []
        )

        if not zones:
            zones.add(
                self._primary_zone(
                    assessment
                )
            )

        return zones

    def _update_zone_risk(
        self,
        assessment: dict[str, Any],
    ) -> None:
        state = self.state

        # Reduce old risk gradually.
        for zone in state.zones.values():
            current_risk = safe_float(
                read_value(
                    zone,
                    "risk_score",
                    5,
                ),
                5,
            )

            reduced_risk = max(
                5.0,
                current_risk * 0.85,
            )

            write_value(
                zone,
                "risk_score",
                round(
                    reduced_risk,
                    2,
                ),
            )

            if reduced_risk < 25:
                write_value(
                    zone,
                    "severity",
                    "NORMAL",
                )

                write_value(
                    zone,
                    "alarm_active",
                    False,
                )

        affected_zones = (
            self._affected_zones(
                assessment
            )
        )

        final_score = safe_float(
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

        # Directly affected zones.
        for zone_id in affected_zones:
            zone = state.zones.get(zone_id)

            if zone is None:
                continue

            write_value(
                zone,
                "risk_score",
                final_score,
            )

            write_value(
                zone,
                "severity",
                severity,
            )

            write_value(
                zone,
                "alarm_active",
                severity
                in {
                    "CRITICAL",
                    "EMERGENCY",
                },
            )

        compound = assessment.get(
            "compound_risk",
            {},
        )

        if not isinstance(
            compound,
            dict,
        ):
            return

        propagation_paths = (
            compound.get(
                "propagation_paths",
                [],
            )
            or []
        )

        # Risk transferred to indirectly connected zones.
        for path in propagation_paths:
            if not isinstance(path, dict):
                continue

            target_zone_id = path.get(
                "target_zone"
            )

            if (
                not target_zone_id
                or target_zone_id
                in affected_zones
            ):
                continue

            target_zone = state.zones.get(
                target_zone_id
            )

            if target_zone is None:
                continue

            probability = safe_float(
                path.get(
                    "propagation_probability",
                    0,
                )
            )

            propagated_score = round(
                final_score * probability,
                2,
            )

            current_score = safe_float(
                read_value(
                    target_zone,
                    "risk_score",
                    0,
                )
            )

            if propagated_score > current_score:
                write_value(
                    target_zone,
                    "risk_score",
                    propagated_score,
                )

            if propagated_score >= 85:
                propagated_severity = (
                    "EMERGENCY"
                )
            elif propagated_score >= 70:
                propagated_severity = (
                    "CRITICAL"
                )
            elif propagated_score >= 45:
                propagated_severity = (
                    "HIGH"
                )
            elif propagated_score >= 25:
                propagated_severity = (
                    "CAUTION"
                )
            else:
                propagated_severity = (
                    "NORMAL"
                )

            write_value(
                target_zone,
                "severity",
                propagated_severity,
            )

            if propagated_score >= 70:
                write_value(
                    target_zone,
                    "alarm_active",
                    True,
                )

    # =====================================================
    # Emergency creation
    # =====================================================

    def _trigger_emergency(
        self,
        assessment: dict[str, Any],
    ) -> None:
        state = self.state

        state.active_incident_id = (
            f"INCIDENT-2026-"
            f"{state.tick:04d}"
        )

        affected_zones = (
            self._affected_zones(
                assessment
            )
        )

        for worker in state.workers.values():
            worker_zone = read_value(
                worker,
                "zone_id",
            )

            if worker_zone in affected_zones:
                write_value(
                    worker,
                    "exposed",
                    True,
                )

                write_value(
                    worker,
                    "evacuation_status",
                    "EXPOSED",
                )

        exposed_workers = sum(
            bool(
                read_value(
                    worker,
                    "exposed",
                    False,
                )
            )
            for worker in state.workers.values()
        )

        try:
            plan = coordinator.create_emergency_plan(
                state,
                assessment,
            )

            if plan is None:
                plan = {
                    "actions": [],
                    "activation_reason": (
                        "Emergency plan was not activated."
                    ),
                }

        except Exception as exc:
            plan = {
                "actions": [],
                "plan_generation_error": (
                    f"{type(exc).__name__}: {exc}"
                ),
            }

        if isinstance(plan, dict):
            state.emergency.update(plan)

        compound = assessment.get(
            "compound_risk",
            {},
        )

        if not isinstance(
            compound,
            dict,
        ):
            compound = {}

        state.emergency.update(
            {
                "response_state": (
                    "EMERGENCY_DECLARED"
                ),
                "compound_risk_detected": (
                    assessment.get(
                        "compound_risk_detected",
                        False,
                    )
                ),
                "compound_risk_score": (
                    assessment.get(
                        "compound_risk_score",
                        0,
                    )
                ),
                "risk_score_before_response": (
                    assessment.get(
                        "final_score",
                        0,
                    )
                ),
                "current_risk_score": (
                    assessment.get(
                        "final_score",
                        0,
                    )
                ),
                "affected_zones": sorted(
                    affected_zones
                ),
                "propagation_paths": (
                    compound.get(
                        "propagation_paths",
                        [],
                    )
                ),
                "workers_exposed": (
                    exposed_workers
                ),
                "workers_evacuated": 0,
                "missing_workers": (
                    exposed_workers
                ),
                "team_status": "NOTIFIED",
                "acknowledged": False,
                "permit_suspended": False,
                "equipment_isolated": False,
                "evacuation_started": False,
                "worker_accounting_confirmed": (
                    False
                ),
                "mitigation_started": False,
                "fire_suppression_active": (
                    False
                ),
                "ventilation_active": False,
                "gas_supply_isolated": False,
                "recovery_progress": 0,
                "automatic_actions": [],
                "started_at": now_iso(),
                "response_started_tick": state.tick,
                "response_elapsed_seconds": 0,
                "estimated_completion_seconds": 75,
                "stable_ticks": 0,
            }
        )

        state.stage = "EMERGENCY"

        rules = assessment.get(
            "rules_triggered",
            [],
        )

        rule_message = (
            ", ".join(
                str(rule)
                for rule in rules
            )
            if rules
            else "compound plant risk"
        )

        self.timeline(
            (
                f"{state.active_incident_id} "
                f"created: {rule_message}"
            ),
            "EMERGENCY",
        )

        self._set_response_state(
            "EMERGENCY_DECLARED",
            "Automatic emergency response initiated.",
            "EMERGENCY",
        )

    # =====================================================
    # Automatic emergency response
    # =====================================================

    def _record_automatic_action(
        self,
        action: str,
        status: str,
        affected_count: int = 0,
        details: str | None = None,
    ) -> None:
        actions = self.state.emergency.setdefault(
            "automatic_actions",
            [],
        )

        existing = next(
            (
                item
                for item in actions
                if item.get("action")
                == action
            ),
            None,
        )

        payload = {
            "action": action,
            "status": status,
            "affected_count": (
                affected_count
            ),
            "tick": self.state.tick,
            "timestamp": now_iso(),
        }

        if details:
            payload["details"] = details

        if existing:
            existing.update(payload)
        else:
            actions.append(payload)

        self.state.emergency[
            "automatic_actions"
        ] = actions[-50:]

    def _run_automatic_response(
        self,
        assessment: dict[str, Any],
    ) -> None:
        state = self.state
        emergency = state.emergency

        if not state.auto_response:
            state.stage = "AWAITING_RESPONSE"
            self._set_response_state(
                "AWAITING_RESPONSE",
                "Emergency detected. Automatic response is disabled.",
                "EMERGENCY",
            )
            return

        started_tick = int(
            safe_float(
                emergency.get("response_started_tick", state.tick),
                state.tick,
            )
        )
        elapsed = max(0, state.tick - started_tick)
        affected_zones = self._affected_zones(assessment)

        emergency["approval_mode"] = (
            "HUMAN_ASSISTED"
            if state.human_approval_mode
            else "FULLY_AUTOMATIC"
        )

        # Phase 1: confirm incident.
        if elapsed < 4:
            state.stage = "INCIDENT_CONFIRMED"
            self._set_response_state(
                "INCIDENT_CONFIRMED",
                "AI agents confirmed the hazardous event.",
                "EMERGENCY",
            )
            emergency["team_status"] = "NOTIFIED"
            self._record_automatic_action(
                "confirm_incident",
                "COMPLETED",
                len(affected_zones),
            )
            return

        # Phase 2: suspend affected permits.
        if elapsed < 9:
            state.stage = "PERMIT_LOCKOUT"
            self._set_response_state(
                "PERMIT_LOCKOUT",
                "Unsafe work permits are being suspended.",
                "EMERGENCY",
            )

            suspended_count = 0
            active_count = 0

            for permit in state.permits.values():
                if read_value(permit, "zone_id") not in affected_zones:
                    continue

                status = str(
                    read_value(permit, "status", "")
                ).upper()

                if status == "ACTIVE":
                    active_count += 1
                    write_value(permit, "status", "SUSPENDED")
                    write_value(
                        permit,
                        "suspended_reason",
                        "Automatic compound-risk emergency interlock",
                    )
                    suspended_count += 1

            emergency["permit_suspended"] = (
                suspended_count > 0 or active_count == 0
            )
            self._record_automatic_action(
                "suspend_permits",
                "COMPLETED",
                suspended_count,
                (
                    "No active affected permit existed."
                    if suspended_count == 0
                    else None
                ),
            )
            return

        # Phase 3: isolate equipment and energy sources.
        if elapsed < 15:
            state.stage = "SOURCE_ISOLATION"
            self._set_response_state(
                "SOURCE_ISOLATION",
                "Affected equipment and energy sources are being isolated.",
                "EMERGENCY",
            )

            isolated_count = 0
            for equipment in state.equipment.values():
                if read_value(equipment, "zone_id") not in affected_zones:
                    continue

                if not bool(
                    read_value(equipment, "isolated", False)
                ):
                    write_value(equipment, "isolated", True)
                    write_value(
                        equipment,
                        "operating_state",
                        "ISOLATED",
                    )
                    isolated_count += 1

            emergency["equipment_isolated"] = True
            emergency["gas_supply_isolated"] = True

            self._record_automatic_action(
                "isolate_equipment",
                "COMPLETED",
                isolated_count,
            )
            self._record_automatic_action(
                "isolate_gas_supply",
                "COMPLETED",
                len(affected_zones),
            )
            return

        # Phase 4: evacuate exposed workers.
        if elapsed < 24:
            state.stage = "EVACUATION"
            emergency["evacuation_started"] = True
            emergency["team_status"] = "RESPONDING"

            self._set_response_state(
                "EVACUATION_ACTIVE",
                "Exposed workers are evacuating to the assembly area.",
                "EMERGENCY",
            )
            self._record_automatic_action(
                "start_evacuation",
                "IN_PROGRESS",
                int(
                    safe_float(
                        emergency.get("workers_exposed", 0)
                    )
                ),
            )
            return

        # Phase 5: activate mitigation systems.
        state.stage = "MITIGATION"
        emergency["evacuation_started"] = True
        emergency["mitigation_started"] = True
        emergency["ventilation_active"] = True
        emergency["gas_supply_isolated"] = True

        compound = assessment.get("compound_risk", {})
        risk_types = {
            str(value).lower()
            for value in (
                compound.get("risk_types", [])
                if isinstance(compound, dict)
                else []
            )
        }
        recommendations = {
            str(value).lower()
            for value in assessment.get(
                "recommended_actions",
                [],
            )
        }

        fire_related = (
            any(
                "fire" in value or "ignition" in value
                for value in risk_types
            )
            or any(
                "fire" in value or "suppression" in value
                for value in recommendations
            )
            or any(
                safe_float(
                    read_value(
                        camera,
                        "fire_confidence",
                        0,
                    )
                )
                >= 0.1
                for camera in state.vision.values()
            )
        )

        emergency["fire_suppression_active"] = fire_related

        self._set_response_state(
            "MITIGATION_ACTIVE",
            "Ventilation, source isolation, and suppression systems are reducing the hazard.",
            "HIGH",
        )
        self._record_automatic_action(
            "increase_ventilation",
            "IN_PROGRESS",
            len(affected_zones),
        )

        if fire_related:
            self._record_automatic_action(
                "activate_fire_suppression",
                "IN_PROGRESS",
                len(affected_zones),
            )

    # =====================================================
    # Worker evacuation
    # =====================================================

    def _evacuate(self) -> None:
        state = self.state

        assembly = state.zones.get(
            "ASSEMBLY-01"
        )

        if assembly is None:
            return

        assembly_x = safe_float(
            read_value(
                assembly,
                "x",
                70,
            ),
            70,
        )

        assembly_y = safe_float(
            read_value(
                assembly,
                "y",
                78,
            ),
            78,
        )

        evacuated = 0

        for worker in state.workers.values():
            exposed = bool(
                read_value(
                    worker,
                    "exposed",
                    False,
                )
            )

            evacuation_status = str(
                read_value(
                    worker,
                    "evacuation_status",
                    "",
                )
            ).upper()

            if exposed:
                write_value(
                    worker,
                    "evacuation_status",
                    "EVACUATING",
                )

                worker_x = safe_float(
                    read_value(
                        worker,
                        "x",
                        0,
                    )
                )

                worker_y = safe_float(
                    read_value(
                        worker,
                        "y",
                        0,
                    )
                )

                dx = (
                    assembly_x - worker_x
                )

                dy = (
                    assembly_y - worker_y
                )

                distance = max(
                    0.01,
                    math.hypot(dx, dy),
                )

                movement = min(
                    1.8,
                    distance,
                )

                new_x = (
                    worker_x
                    + dx
                    / distance
                    * movement
                )

                new_y = (
                    worker_y
                    + dy
                    / distance
                    * movement
                )

                write_value(
                    worker,
                    "x",
                    new_x,
                )

                write_value(
                    worker,
                    "y",
                    new_y,
                )

                if distance <= 2.2:
                    write_value(
                        worker,
                        "zone_id",
                        "ASSEMBLY-01",
                    )

                    write_value(
                        worker,
                        "exposed",
                        False,
                    )

                    write_value(
                        worker,
                        "evacuation_status",
                        "SAFE",
                    )

                    evacuation_status = (
                        "SAFE"
                    )

            if evacuation_status == "SAFE":
                evacuated += 1

        original_exposed = int(
            safe_float(
                state.emergency.get(
                    "workers_exposed",
                    0,
                )
            )
        )

        missing_workers = max(
            0,
            original_exposed - evacuated,
        )

        state.emergency[
            "workers_evacuated"
        ] = evacuated

        state.emergency[
            "missing_workers"
        ] = missing_workers

        if missing_workers == 0:
            state.emergency[
                "worker_accounting_confirmed"
            ] = True

            self._record_automatic_action(
                action="start_evacuation",
                status="COMPLETED",
                affected_count=evacuated,
            )

            self._record_automatic_action(
                action="worker_accounting",
                status="COMPLETED",
                affected_count=evacuated,
            )

    # =====================================================
    # Automatic hazard mitigation
    # =====================================================

    def _apply_auto_mitigation(
        self,
        assessment: dict[str, Any],
    ) -> None:
        state = self.state
        emergency = state.emergency

        if (
            not state.auto_response
            or not emergency.get(
                "mitigation_started",
                False,
            )
        ):
            return

        affected_zones = (
            self._affected_zones(
                assessment
            )
        )

        ventilation_active = bool(
            emergency.get(
                "ventilation_active",
                False,
            )
        )

        gas_isolated = bool(
            emergency.get(
                "gas_supply_isolated",
                False,
            )
        )

        fire_suppression = bool(
            emergency.get(
                "fire_suppression_active",
                False,
            )
        )

        # ---------------------------------------------
        # Reduce unsafe sensor values gradually
        # ---------------------------------------------

        for sensor in state.sensors.values():
            zone_id = read_value(
                sensor,
                "zone_id",
            )

            if zone_id not in affected_zones:
                continue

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
                    0,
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

            new_value = value

            # Combustible gas reduction.
            if (
                sensor_type
                in {
                    "methane",
                    "ch4",
                    "combustible_gas",
                    "gas",
                }
                and (
                    ventilation_active
                    or gas_isolated
                )
            ):
                target = safe_float(
                    safe_max,
                    0.5,
                )

                reduction = max(
                    0.15,
                    abs(
                        value - target
                    )
                    * 0.12,
                )

                new_value = max(
                    target * 0.7,
                    value - reduction,
                )

            # High temperature reduction.
            elif (
                sensor_type
                in {
                    "temperature",
                    "temp",
                }
                and fire_suppression
            ):
                target = safe_float(
                    safe_max,
                    value,
                )

                if value > target:
                    new_value = max(
                        target * 0.92,
                        value
                        - max(
                            1.0,
                            (
                                value
                                - target
                            )
                            * 0.10,
                        ),
                    )

            # High pressure relief.
            elif sensor_type == "pressure":
                target = safe_float(
                    safe_max,
                    value,
                )

                if value > target:
                    new_value = max(
                        target * 0.95,
                        value
                        - max(
                            0.5,
                            (
                                value
                                - target
                            )
                            * 0.12,
                        ),
                    )

            # Oxygen recovery in confined spaces.
            elif sensor_type in {
                "oxygen",
                "o2",
            }:
                target_min = safe_float(
                    safe_min,
                    19.5,
                )

                if value < target_min:
                    new_value = min(
                        20.8,
                        value + 0.15,
                    )

            if new_value != value:
                write_value(
                    sensor,
                    "value",
                    new_value,
                )

                direction = (
                    "decreasing"
                    if new_value < value
                    else "increasing"
                )

                write_value(
                    sensor,
                    "trend",
                    direction,
                )

                write_value(
                    sensor,
                    "rate_of_change",
                    round(
                        new_value - value,
                        4,
                    ),
                )

                anomaly_score = safe_float(
                    read_value(
                        sensor,
                        "anomaly_score",
                        0,
                    )
                )

                write_value(
                    sensor,
                    "anomaly_score",
                    max(
                        0.0,
                        anomaly_score
                        - 0.04,
                    ),
                )

        # ---------------------------------------------
        # Reduce visual fire and smoke confidence
        # ---------------------------------------------

        for camera in state.vision.values():
            zone_id = read_value(
                camera,
                "zone_id",
            )

            if zone_id not in affected_zones:
                continue

            if fire_suppression:
                fire_confidence = (
                    safe_float(
                        read_value(
                            camera,
                            "fire_confidence",
                            0,
                        )
                    )
                )

                smoke_confidence = (
                    safe_float(
                        read_value(
                            camera,
                            "smoke_confidence",
                            0,
                        )
                    )
                )

                write_value(
                    camera,
                    "fire_confidence",
                    max(
                        0.0,
                        fire_confidence
                        - 0.06,
                    ),
                )

                write_value(
                    camera,
                    "smoke_confidence",
                    max(
                        0.0,
                        smoke_confidence
                        - 0.04,
                    ),
                )

        # ---------------------------------------------
        # Reduce zone smoke and gas-cloud display
        # ---------------------------------------------

        for zone_id in affected_zones:
            zone = state.zones.get(zone_id)

            if zone is None:
                continue

            gas_radius = safe_float(
                read_value(
                    zone,
                    "gas_cloud_radius",
                    0,
                )
            )

            smoke_level = safe_float(
                read_value(
                    zone,
                    "smoke_level",
                    0,
                )
            )

            if ventilation_active:
                write_value(
                    zone,
                    "gas_cloud_radius",
                    max(
                        0.0,
                        gas_radius - 0.35,
                    ),
                )

            if fire_suppression:
                write_value(
                    zone,
                    "smoke_level",
                    max(
                        0.0,
                        smoke_level - 0.04,
                    ),
                )

    # =====================================================
    # Recovery evaluation
    # =====================================================

    def _sensor_is_safe(
        self,
        sensor: Any,
    ) -> bool:
        value = safe_float(
            read_value(
                sensor,
                "value",
                0,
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

        if (
            safe_min is not None
            and value
            < safe_float(safe_min)
        ):
            return False

        if (
            safe_max is not None
            and value
            > safe_float(safe_max)
        ):
            return False

        return True

    def _update_recovery_state(
        self,
        assessment: dict[str, Any],
    ) -> None:
        state = self.state
        emergency = state.emergency
        affected_zones = self._affected_zones(assessment)

        affected_sensors = [
            sensor
            for sensor in state.sensors.values()
            if read_value(sensor, "zone_id") in affected_zones
        ]

        safe_sensor_count = sum(
            self._sensor_is_safe(sensor)
            for sensor in affected_sensors
        )
        sensor_progress = (
            safe_sensor_count / len(affected_sensors)
            if affected_sensors
            else 1.0
        )

        workers_exposed = int(
            safe_float(emergency.get("workers_exposed", 0))
        )
        workers_evacuated = int(
            safe_float(emergency.get("workers_evacuated", 0))
        )
        worker_progress = (
            workers_evacuated / workers_exposed
            if workers_exposed > 0
            else 1.0
        )

        isolation_progress = (
            1.0
            if emergency.get("equipment_isolated", False)
            else 0.0
        )

        affected_active_permits = [
            permit
            for permit in state.permits.values()
            if (
                read_value(permit, "zone_id") in affected_zones
                and str(
                    read_value(permit, "status", "")
                ).upper()
                == "ACTIVE"
            )
        ]
        permit_progress = (
            1.0
            if (
                emergency.get("permit_suspended", False)
                or not affected_active_permits
            )
            else 0.0
        )

        base_progress = (
            sensor_progress * 45
            + worker_progress * 30
            + isolation_progress * 15
            + permit_progress * 10
        )
        previous_progress = safe_float(
            emergency.get("recovery_progress", 0)
        )

        recovery_progress = min(
            99.0,
            max(
                previous_progress,
                min(base_progress, previous_progress + 4.0),
            ),
        )
        emergency["recovery_progress"] = round(
            recovery_progress,
            1,
        )
        emergency["current_risk_score"] = round(
            safe_float(
                state.plant_risk,
                assessment.get("final_score", 0),
            ),
            2,
        )

        visual_hazards_safe = all(
            (
                safe_float(
                    read_value(
                        state.zones.get(zone_id),
                        "gas_cloud_radius",
                        0,
                    )
                )
                <= 0.1
                and safe_float(
                    read_value(
                        state.zones.get(zone_id),
                        "smoke_level",
                        0,
                    )
                )
                <= 0.1
            )
            for zone_id in affected_zones
            if state.zones.get(zone_id) is not None
        )

        fire_safe = all(
            safe_float(
                read_value(
                    camera,
                    "fire_confidence",
                    0,
                )
            )
            <= 0.1
            for camera in state.vision.values()
            if read_value(camera, "zone_id") in affected_zones
        )

        all_sensors_safe = sensor_progress >= 1.0
        all_workers_safe = (
            emergency.get("missing_workers", 0) == 0
            and emergency.get(
                "worker_accounting_confirmed",
                False,
            )
        )
        all_safe = (
            all_sensors_safe
            and all_workers_safe
            and visual_hazards_safe
            and fire_safe
        )

        if all_safe:
            emergency["stable_ticks"] = (
                int(
                    safe_float(
                        emergency.get("stable_ticks", 0)
                    )
                )
                + 1
            )
            state.stage = "RECOVERY"

            self._set_response_state(
                "STABILIZING",
                "Hazard levels are safe. The system is verifying stable recovery.",
                "HIGH",
            )

            state.plant_risk = max(
                5.0,
                safe_float(state.plant_risk, 0) * 0.86,
            )
            emergency["current_risk_score"] = round(
                state.plant_risk,
                2,
            )

            for zone_id in affected_zones:
                zone = state.zones.get(zone_id)
                if zone is None:
                    continue

                reduced_risk = max(
                    5.0,
                    safe_float(
                        read_value(zone, "risk_score", 5),
                        5,
                    )
                    * 0.86,
                )
                write_value(
                    zone,
                    "risk_score",
                    round(reduced_risk, 2),
                )

                if reduced_risk < 25:
                    write_value(zone, "severity", "NORMAL")
                    write_value(zone, "alarm_active", False)

            if (
                emergency["stable_ticks"] >= 8
                and state.plant_risk < 25
            ):
                self._complete_recovery()
        else:
            emergency["stable_ticks"] = 0

            if recovery_progress >= 55:
                state.stage = "MITIGATION"
                self._set_response_state(
                    "MITIGATION_ACTIVE",
                    "Emergency controls are gradually reducing the risk.",
                    "HIGH",
                )

    def _complete_recovery(self) -> None:
        state = self.state
        emergency = state.emergency

        self._set_response_state(
            "RECOVERY",
            "Plant risk has been stabilized. Controlled recovery is in progress.",
            "CAUTION",
        )

        # Keep equipment isolated until the recovery
        # procedure finishes, then mark it safe for review.
        for equipment in (
            state.equipment.values()
        ):
            if bool(
                read_value(
                    equipment,
                    "isolated",
                    False,
                )
            ):
                write_value(
                    equipment,
                    "operating_state",
                    "SAFE_SHUTDOWN",
                )

        emergency[
            "recovery_progress"
        ] = 100

        emergency[
            "current_risk_score"
        ] = round(
            state.plant_risk,
            2,
        )

        emergency[
            "fire_suppression_active"
        ] = False

        emergency[
            "ventilation_active"
        ] = False

        emergency[
            "team_status"
        ] = "RECOVERY COMPLETE"

        emergency[
            "resolved_at"
        ] = now_iso()

        emergency[
            "response_state"
        ] = "NORMAL"

        state.severity = "NORMAL"
        state.stage = "NORMAL"
        state.plant_risk = 5

        for zone in state.zones.values():
            write_value(
                zone,
                "risk_score",
                5.0,
            )

            write_value(
                zone,
                "gas_cloud_radius",
                0.0,
            )

            write_value(
                zone,
                "smoke_level",
                0.0,
            )

            if safe_float(
                read_value(
                    zone,
                    "risk_score",
                    5,
                )
            ) < 25:
                write_value(
                    zone,
                    "severity",
                    "NORMAL",
                )

                write_value(
                    zone,
                    "alarm_active",
                    False,
                )

        self._record_automatic_action(
            action="plant_stabilization",
            status="COMPLETED",
            affected_count=len(
                emergency.get(
                    "affected_zones",
                    [],
                )
            ),
        )

        self.timeline(
            (
                f"{state.active_incident_id} "
                "resolved. Plant returned to "
                "a controlled safe condition."
            ),
            "NORMAL",
        )

        # Stop the dangerous scenario from immediately
        # recreating the same emergency.
        state.scenario = "normal_operation"

        # Preserve the incident data in emergency while
        # clearing the active-incident lock.
        emergency[
            "last_incident_id"
        ] = state.active_incident_id

        state.active_incident_id = None

        self._last_response_state = (
            "NORMAL"
        )

    # =====================================================
    # WebSocket event generation
    # =====================================================

    def _incremental_events(
        self,
        assessment: dict[str, Any],
    ) -> list[SimulationEvent]:
        state = self.state
        events: list[SimulationEvent] = []

        for sensor in state.sensors.values():
            events.append(
                SimulationEvent(
                    "sensor_update",
                    {
                        "sensor": (
                            sensor.__dict__
                            if hasattr(
                                sensor,
                                "__dict__",
                            )
                            else sensor
                        )
                    },
                    state.severity,
                    read_value(
                        sensor,
                        "zone_id",
                    ),
                    read_value(
                        sensor,
                        "id",
                    ),
                    state.active_incident_id,
                )
            )

        for equipment in (
            state.equipment.values()
        ):
            events.append(
                SimulationEvent(
                    "equipment_update",
                    {
                        "equipment": (
                            equipment.__dict__
                            if hasattr(
                                equipment,
                                "__dict__",
                            )
                            else equipment
                        )
                    },
                    state.severity,
                    read_value(
                        equipment,
                        "zone_id",
                    ),
                    read_value(
                        equipment,
                        "id",
                    ),
                    state.active_incident_id,
                )
            )

        events.append(
            SimulationEvent(
                "worker_location_update",
                {
                    "workers": [
                        (
                            worker.__dict__
                            if hasattr(
                                worker,
                                "__dict__",
                            )
                            else worker
                        )
                        for worker
                        in state.workers.values()
                    ]
                },
                state.severity,
                correlation_id=(
                    state.active_incident_id
                ),
            )
        )

        events.append(
            SimulationEvent(
                "zone_risk_update",
                {
                    "zones": [
                        (
                            zone.__dict__
                            if hasattr(
                                zone,
                                "__dict__",
                            )
                            else zone
                        )
                        for zone
                        in state.zones.values()
                    ],
                    "plant_risk": (
                        state.plant_risk
                    ),
                },
                state.severity,
                correlation_id=(
                    state.active_incident_id
                ),
            )
        )

        events.append(
            SimulationEvent(
                "agent_decision",
                assessment,
                state.severity,
                self._primary_zone(
                    assessment
                ),
                "risk-fusion-agent",
                state.active_incident_id,
            )
        )

        compound = assessment.get(
            "compound_risk",
            {},
        )

        if (
            isinstance(compound, dict)
            and compound.get(
                "compound_risk_detected",
                False,
            )
        ):
            events.append(
                SimulationEvent(
                    "compound_risk_detected",
                    compound,
                    compound.get(
                        "severity",
                        state.severity,
                    ),
                    self._primary_zone(
                        assessment
                    ),
                    "compound-risk-agent",
                    state.active_incident_id,
                )
            )

        if state.emergency.get(
            "evacuation_started",
            False,
        ):
            events.append(
                SimulationEvent(
                    "evacuation_update",
                    dict(state.emergency),
                    "EMERGENCY",
                    correlation_id=(
                        state.active_incident_id
                    ),
                )
            )

        if state.active_incident_id:
            events.append(
                SimulationEvent(
                    "emergency_response_update",
                    {
                        **dict(state.emergency),
                        "incident_id": (
                            state.active_incident_id
                        ),
                        "stage": state.stage,
                        "plant_risk": state.plant_risk,
                        "severity": state.severity,
                    },
                    state.severity,
                    self._primary_zone(
                        assessment
                    ),
                    "emergency-orchestrator",
                    state.active_incident_id,
                )
            )

        return events

    # =====================================================
    # WebSocket broadcasting
    # =====================================================

    async def _broadcast_event(
        self,
        event: SimulationEvent,
    ) -> None:
        await self._broadcast(
            event_type=event.event_type,
            payload=event.payload,
            severity=event.severity,
            zone_id=event.zone_id,
            source_id=event.source_id,
            correlation_id=(
                event.correlation_id
            ),
            metadata=event.metadata,
        )

    async def _broadcast(
        self,
        event_type: str,
        payload: Any,
        severity: str = "NORMAL",
        zone_id: str | None = None,
        source_id: str | None = None,
        correlation_id: str | None = None,
        metadata: dict[
            str,
            Any,
        ]
        | None = None,
    ) -> None:
        envelope = EventEnvelope(
            event_type=event_type,
            plant_id=self.state.plant_id,
            zone_id=zone_id,
            source_id=source_id,
            correlation_id=(
                correlation_id
            ),
            severity=severity,
            payload=payload,
            metadata={
                "simulation": True,
                "scenario": (
                    self.state.scenario
                ),
                "tick": self.state.tick,
                "schema_version": "1.0",
                **(metadata or {}),
            },
        )

        await manager.broadcast(
            self.state.plant_id,
            envelope,
        )

    # =====================================================
    # Manual emergency actions
    # =====================================================

    async def action(
        self,
        action: str,
    ) -> dict[str, Any]:
        state = self.state

        if not state.active_incident_id:
            raise ValueError(
                "No active incident"
            )

        action = action.strip().lower()

        mapping = {
            "acknowledge": "ACK",
            "suspend_permit": "SUSPEND",
            "isolate": "ISOLATE",
            "evacuate": "EVACUATE",
            "account": "ACCOUNT",
        }

        if action not in mapping:
            raise ValueError(
                f"Unknown action: {action}"
            )

        if action == "acknowledge":
            state.emergency[
                "acknowledged"
            ] = True

        elif action == "suspend_permit":
            state.emergency[
                "permit_suspended"
            ] = True

            for permit in (
                state.permits.values()
            ):
                permit_status = str(
                    read_value(
                        permit,
                        "status",
                        "",
                    )
                ).upper()

                if permit_status == "ACTIVE":
                    write_value(
                        permit,
                        "status",
                        "SUSPENDED",
                    )

                    write_value(
                        permit,
                        "suspended_reason",
                        (
                            "Approved emergency "
                            "action"
                        ),
                    )

        elif action == "isolate":
            state.emergency[
                "equipment_isolated"
            ] = True

            latest_assessment = (
                state.agent_decisions[-1]
                if state.agent_decisions
                else {}
            )

            affected_zones = (
                self._affected_zones(
                    latest_assessment
                )
            )

            for equipment in (
                state.equipment.values()
            ):
                if read_value(
                    equipment,
                    "zone_id",
                ) in affected_zones:
                    write_value(
                        equipment,
                        "isolated",
                        True,
                    )

                    write_value(
                        equipment,
                        "operating_state",
                        "ISOLATED",
                    )

        elif action == "evacuate":
            state.emergency[
                "evacuation_started"
            ] = True

        elif action == "account":
            if (
                state.emergency.get(
                    "missing_workers",
                    0,
                )
                == 0
            ):
                state.emergency[
                    "worker_accounting_confirmed"
                ] = True

        for item in state.emergency.get(
            "actions",
            [],
        ):
            if (
                item.get("id")
                == mapping[action]
            ):
                item["status"] = "COMPLETED"

        timeline_item = self.timeline(
            (
                "Emergency action completed: "
                f"{action}"
            ),
            "HIGH",
        )

        await self._broadcast(
            event_type=(
                "incident_timeline_update"
            ),
            payload=timeline_item,
            severity="HIGH",
            correlation_id=(
                state.active_incident_id
            ),
        )

        return state.emergency
    
    
    def background_status(
        self,
    ) -> dict[str, Any]:
        task_status = "NOT_CREATED"
        task_error: str | None = None

        if self._task is not None:
            if self._task.done():
                task_status = "STOPPED"

                try:
                    exception = self._task.exception()

                    if exception:
                        task_status = "FAILED"
                        task_error = (
                            f"{type(exception).__name__}: "
                            f"{exception}"
                        )

                except asyncio.CancelledError:
                    task_status = "CANCELLED"

                except asyncio.InvalidStateError:
                    task_status = "UNKNOWN"

            else:
                task_status = "RUNNING"

        return {
            "task_status": task_status,
            "task_error": task_error,
            "simulation_running": (
                self.state.running
            ),
            "scenario": self.state.scenario,
            "tick": self.state.tick,
            "stage": self.state.stage,
            "severity": self.state.severity,
            "active_incident_id": (
                self.state.active_incident_id
            ),
        }

engine = SimulationEngine()