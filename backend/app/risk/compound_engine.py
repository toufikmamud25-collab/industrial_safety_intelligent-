from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from app.risk.plant_graph import (
    PlantGraph,
    plant_graph,
)
from app.risk.risk_rules import (
    COMPOUND_RISK_RULES,
    CompoundRiskContext,
    CompoundRuleResult,
)


SEVERITY_PRIORITY = {
    "NORMAL": 0,
    "CAUTION": 1,
    "HIGH": 2,
    "CRITICAL": 3,
    "EMERGENCY": 4,
}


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


def as_dictionary(
    value: Any,
) -> dict[str, Any]:
    if isinstance(value, dict):
        return value

    return {}


def as_list(
    value: Any,
) -> list[Any]:
    if isinstance(value, list):
        return value

    return []


class CompoundRiskEngine:
    """
    Correlates sensor, equipment, vision, permit,
    worker and zone conditions.

    It detects risks that cannot be discovered by
    evaluating each signal independently.
    """

    def __init__(
        self,
        graph: PlantGraph | None = None,
    ) -> None:
        self.graph = graph or plant_graph

    def build_context(
        self,
        state: Any,
    ) -> CompoundRiskContext:
        return CompoundRiskContext(
            zones=as_dictionary(
                read_value(
                    state,
                    "zones",
                    {},
                )
            ),
            sensors=as_dictionary(
                read_value(
                    state,
                    "sensors",
                    {},
                )
            ),
            equipment=as_dictionary(
                read_value(
                    state,
                    "equipment",
                    {},
                )
            ),
            permits=as_dictionary(
                read_value(
                    state,
                    "permits",
                    {},
                )
            ),
            workers=as_dictionary(
                read_value(
                    state,
                    "workers",
                    {},
                )
            ),
            vision=as_dictionary(
                read_value(
                    state,
                    "vision",
                    {},
                )
            ),
            agent_decisions=as_list(
                read_value(
                    state,
                    "agent_decisions",
                    [],
                )
            ),
        )

    def evaluate_rules(
        self,
        context: CompoundRiskContext,
    ) -> list[CompoundRuleResult]:
        results: list[CompoundRuleResult] = []

        for rule in COMPOUND_RISK_RULES:
            try:
                result = rule.evaluator(
                    context
                )

                if result.matched:
                    results.append(result)

            except Exception as exc:
                results.append(
                    CompoundRuleResult(
                        rule_id=rule.rule_id,
                        matched=False,
                        risk_type="rule_execution_error",
                        score=0,
                        confidence=0,
                        severity="NORMAL",
                        affected_zones=[],
                        contributing_signals=[],
                        reasons=[
                            f"Rule {rule.rule_id} "
                            f"failed: {exc}"
                        ],
                        recommended_actions=[],
                        metadata={
                            "error": str(exc),
                        },
                    )
                )

        return results

    def calculate_propagation(
        self,
        results: list[CompoundRuleResult],
    ) -> list[dict[str, Any]]:
        paths: list[dict[str, Any]] = []

        source_zones: set[str] = set()

        for result in results:
            source_zones.update(
                result.affected_zones
            )

        for zone_id in source_zones:
            paths.extend(
                self.graph.propagation_paths(
                    source=zone_id,
                    max_depth=4,
                    minimum_probability=0.12,
                )
            )

        unique: dict[
            tuple[str, str, tuple[str, ...]],
            dict[str, Any],
        ] = {}

        for item in paths:
            key = (
                item["source_zone"],
                item["target_zone"],
                tuple(item["path"]),
            )

            existing = unique.get(key)

            if (
                existing is None
                or item[
                    "propagation_probability"
                ]
                > existing[
                    "propagation_probability"
                ]
            ):
                unique[key] = item

        return sorted(
            unique.values(),
            key=lambda item: item[
                "propagation_probability"
            ],
            reverse=True,
        )[:20]

    def _overall_severity(
        self,
        results: list[CompoundRuleResult],
        score: float,
    ) -> str:
        rule_severity = max(
            (
                result.severity
                for result in results
            ),
            key=lambda severity: (
                SEVERITY_PRIORITY.get(
                    severity,
                    0,
                )
            ),
            default="NORMAL",
        )

        score_severity = (
            "EMERGENCY"
            if score >= 85
            else "CRITICAL"
            if score >= 70
            else "HIGH"
            if score >= 45
            else "CAUTION"
            if score >= 25
            else "NORMAL"
        )

        if (
            SEVERITY_PRIORITY.get(
                rule_severity,
                0,
            )
            >= SEVERITY_PRIORITY.get(
                score_severity,
                0,
            )
        ):
            return rule_severity

        return score_severity

    def _compound_score(
        self,
        results: list[CompoundRuleResult],
        propagation_paths: list[
            dict[str, Any]
        ],
    ) -> float:
        if not results:
            return 0.0

        scores = sorted(
            (
                result.score
                for result in results
            ),
            reverse=True,
        )

        highest = scores[0]

        supporting_score = sum(
            score * 0.18
            for score in scores[1:4]
        )

        high_probability_paths = [
            path
            for path in propagation_paths
            if path[
                "propagation_probability"
            ]
            >= 0.50
        ]

        propagation_bonus = min(
            15.0,
            len(high_probability_paths) * 2.5,
        )

        multi_rule_bonus = min(
            10.0,
            max(
                0,
                len(results) - 1,
            )
            * 4.0,
        )

        return round(
            min(
                100.0,
                highest
                + supporting_score
                + propagation_bonus
                + multi_rule_bonus,
            ),
            2,
        )

    def evaluate(
        self,
        state: Any,
    ) -> dict[str, Any]:
        context = self.build_context(state)

        results = self.evaluate_rules(
            context
        )

        matched_results = [
            result
            for result in results
            if result.matched
        ]

        propagation_paths = (
            self.calculate_propagation(
                matched_results
            )
        )
        
        compound_score = self._compound_score(
            matched_results,
            propagation_paths,
        )

        severity = self._overall_severity(
            matched_results,
            compound_score,
        )

        affected_zones = sorted(
            {
                zone
                for result in matched_results
                for zone in result.affected_zones
            }
        )

        signals = sorted(
            {
                signal
                for result in matched_results
                for signal
                in result.contributing_signals
            }
        )

        reasons = [
            reason
            for result in matched_results
            for reason in result.reasons
        ]

        recommended_actions = list(
            dict.fromkeys(
                action
                for result in matched_results
                for action
                in result.recommended_actions
            )
        )

        confidence_values = [
            result.confidence
            for result in matched_results
            if result.confidence > 0
        ]

        confidence = (
            sum(confidence_values)
            / len(confidence_values)
            if confidence_values
            else 0.0
        )

        compound_detected = bool(
            matched_results
        )

        requires_emergency_response = (
            compound_detected
            and (
                compound_score >= 70
                or severity
                in {
                    "CRITICAL",
                    "EMERGENCY",
                }
            )
        )
        
        return {
            "assessment_id": (
                f"COMPOUND-"
                f"{uuid4().hex[:10].upper()}"
            ),
            "timestamp": datetime.now(
                timezone.utc
            ).isoformat(),
            "compound_risk_detected": (
                compound_detected
            ),
            "requires_emergency_response": (
                requires_emergency_response
            ),
            "compound_risk_score": (
                compound_score
            ),
            "severity": severity,
            "confidence": round(
                confidence,
                3,
            ),
            "risk_types": [
                result.risk_type
                for result in matched_results
            ],
            "matched_rules": [
                {
                    "rule_id": result.rule_id,
                    "risk_type": (
                        result.risk_type
                    ),
                    "score": result.score,
                    "confidence": (
                        result.confidence
                    ),
                    "severity": (
                        result.severity
                    ),
                    "affected_zones": (
                        result.affected_zones
                    ),
                    "signals": (
                        result
                        .contributing_signals
                    ),
                    "reasons": (
                        result.reasons
                    ),
                    "recommended_actions": (
                        result
                        .recommended_actions
                    ),
                    "metadata": (
                        result.metadata
                    ),
                }
                for result in matched_results
            ],
            "affected_zones": affected_zones,
            "contributing_signals": signals,
            "reasons": reasons,
            "recommended_actions": (
                recommended_actions
            ),
            "propagation_paths": (
                propagation_paths
            ),
            "highest_propagation_probability": (
                max(
                    (
                        path[
                            "propagation_probability"
                        ]
                        for path
                        in propagation_paths
                    ),
                    default=0.0,
                )
            ),
        }


compound_risk_engine = CompoundRiskEngine()