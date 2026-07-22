from __future__ import annotations

from app.agents.base import AgentDecision, BaseAgent
from app.simulation.models import SimulationState


class WorkerSafetyAgent(BaseAgent):
    agent_id = "worker"
    agent_name = "Worker Safety Agent"

    def evaluate(self, state: SimulationState) -> AgentDecision:
        exposed = [
            worker for worker in state.workers.values()
            if bool(self.read(worker, "exposed", False))
        ]
        unauthorized = [
            worker for worker in state.workers.values()
            if not bool(self.read(worker, "authorized", True))
        ]
        ppe = [
            worker for worker in state.workers.values()
            if not bool(self.read(worker, "ppe_compliant", True))
        ]

        score = min(
            100.0,
            len(exposed) * 18.0
            + len(unauthorized) * 15.0
            + len(ppe) * 10.0,
        )

        context = self.emergency_context(state)
        if (
            not exposed
            and context["worker_accounting_confirmed"]
        ):
            score = min(score, 10.0)

        reasons: list[str] = []
        if exposed:
            reasons.append(f"{len(exposed)} workers are exposed")
        if unauthorized:
            reasons.append(f"{len(unauthorized)} unauthorized workers detected")
        if ppe:
            reasons.append(f"{len(ppe)} PPE non-compliances detected")

        evidence = {
            worker.id: {
                "zone": self.read(worker, "zone_id", None),
                "exposed": self.read(worker, "exposed", False),
                "exposure_seconds": self.read(worker, "exposure_seconds", 0),
                "authorized": self.read(worker, "authorized", True),
                "ppe_compliant": self.read(worker, "ppe_compliant", True),
                "evacuation_status": self.read(
                    worker, "evacuation_status", "UNKNOWN"
                ),
            }
            for worker in state.workers.values()
        }

        return AgentDecision(
            self.agent_id,
            self.agent_name,
            round(score, 1),
            0.98,
            self.severity(score),
            reasons or ["Workers are outside active hazard exposure"],
            evidence,
            [
                "Begin evacuation and worker accounting"
                if exposed
                else "Continue personnel tracking"
            ],
            self.now(),
        )
