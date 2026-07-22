from __future__ import annotations

from app.agents.base import AgentDecision, BaseAgent
from app.simulation.models import SimulationState


class ShiftIntelligenceAgent(BaseAgent):
    agent_id = "shift"
    agent_name = "Shift Intelligence Agent"

    def evaluate(self, state: SimulationState) -> AgentDecision:
        reasons: list[str] = []
        score = 5.0

        unsafe_assets = []
        for equipment in state.equipment.values():
            operating_state = str(
                self.read(equipment, "operating_state", "")
            ).upper()
            if operating_state == "RESTART_COMMAND_WITH_ISOLATION":
                unsafe_assets.append(equipment.id)

        if unsafe_assets:
            score = 90.0
            reasons.extend(
                [
                    "Maintenance isolation was not acknowledged during handover",
                    f"Unsafe restart command issued for: {', '.join(unsafe_assets)}",
                ]
            )
        else:
            # Scenario name alone must not create HIGH risk.
            # It is only weak context until a real unsafe restart exists.
            incomplete = bool(
                self.read(
                    self.read(state, "emergency", {}),
                    "handover_incomplete",
                    False,
                )
            )
            if incomplete:
                score = 35.0
                reasons.append("Shift handover is incomplete")

        return AgentDecision(
            self.agent_id,
            self.agent_name,
            score,
            0.89,
            self.severity(score),
            reasons or ["No unresolved shift-handover issue"],
            {
                "scenario": self.read(state, "scenario", "unknown"),
                "unsafe_restart_assets": unsafe_assets,
            },
            [
                "Block restart and brief incoming operator"
                if unsafe_assets
                else "Maintain handover controls"
            ],
            self.now(),
        )
