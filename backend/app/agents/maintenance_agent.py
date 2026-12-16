from typing import Any, Dict, List
from app.agents.agent_tools import CLAUDE_PROPOSAL_TOOL, get_machine_health
from app.agents.claude_adapter import ClaudeAdapter
from app.simulator.simulation_engine import SimulationEngine


class MaintenanceAgent:
    agent_name = "Maintenance Agent"
    responsibility = "Maintain machine health, prevent AI4I wear/overstrain breakdowns, and schedule PM windows."
    system_prompt = (
        "You are the MX1 Maintenance Agent. Monitor machine health scores, AI4I 2020 tool wear (TWF 200-240 min), "
        "wear*torque overstrain risk (OSF), thermal delta (HDF), and breakdown status. Propose schedule_maintenance "
        "or request_emergency_maintenance with clear risk justification and production impact awareness. "
        "Permitted actions: schedule_maintenance, request_emergency_maintenance, trigger_safety_lockout."
    )

    def __init__(self, claude: ClaudeAdapter):
        self.claude = claude

    def analyze(self, engine: SimulationEngine, use_claude_api: bool = False) -> List[Dict[str, Any]]:
        health_data = get_machine_health(engine)
        now = round(float(engine.env.now), 2)
        summary = {
            "sim_time_hr": now,
            "machines": [
                {
                    "id": m["machine_id"],
                    "status": m["status"],
                    "health": m["health_score"],
                    "wear": m["tool_wear_min"],
                    "fail_prob": m["failure_probability"],
                    "job": m["current_job"],
                }
                for m in health_data
            ],
        }

        if use_claude_api:
            res = self.claude.call_with_tool(
                self.system_prompt,
                {"sim_time_hr": now, "machine_health": health_data},
                CLAUDE_PROPOSAL_TOOL,
            )
            proposals = []
            for p in (res or {}).get("proposals", []):
                proposals.append(
                    {
                        **p,
                        "agent_name": self.agent_name,
                        "reasoning_source": "claude_api",
                        "factory_state_summary": summary,
                    }
                )
            return proposals

        proposals: List[Dict[str, Any]] = []
        for m in health_data:
            mid = m["machine_id"]
            if m["status"] == "Under Maintenance" or mid in engine.active_maintenance_machines:
                continue

            if m["status"] in ("Breakdown", "Safety Lockout"):
                proposals.append(
                    {
                        "agent_name": self.agent_name,
                        "reasoning_source": "local_policy_fallback",
                        "factory_state_summary": summary,
                        "observation": f"{mid} is in {m['status']} state (health={m['health_score']}%, wear={m['tool_wear_min']} min).",
                        "proposed_action": "request_emergency_maintenance",
                        "action_params": {"machine_id": mid, "reason": f"Clear {m['status']} on {mid}"},
                        "reason": f"Immediate corrective repair required to restore {mid} availability and prevent line starvation.",
                        "expected_impact": f"Restores {mid} health >85% and eliminates ongoing downtime cost (${m['downtime_cost_per_hr']}/hr).",
                        "urgency_score": 0.98,
                    }
                )
                continue

            if mid in engine.pending_pm_machines:
                continue

            wear = m["tool_wear_min"]
            wear_torque = m["wear_torque_product"]
            fail_prob = m["failure_probability"]
            health = m["health_score"]

            # Trigger PM proactively before entering AI4I TWF (200-240) or OSF (11000+) zone
            if wear >= 162.0 or wear_torque >= 9000.0 or health < 48.0 or fail_prob >= 0.28:
                urgency = min(0.95, 0.45 + fail_prob * 1.1 + max(0.0, (wear - 162.0) / 80.0))
                proposals.append(
                    {
                        "agent_name": self.agent_name,
                        "reasoning_source": "local_policy_fallback",
                        "factory_state_summary": summary,
                        "observation": (
                            f"{mid} health={health}%, tool_wear={wear} min, wear*torque={wear_torque:.0f}, "
                            f"failure_prob={fail_prob:.2f}, current_job={m['current_job']}."
                        ),
                        "proposed_action": "schedule_maintenance",
                        "action_params": {
                            "machine_id": mid,
                            "reason": f"Preventive tool replacement before AI4I TWF/OSF breakdown (wear={wear:.1f}m)",
                        },
                        "reason": (
                            f"Tool wear ({wear:.1f}m) and failure risk ({fail_prob*100:.1f}%) indicate imminent breakdown "
                            f"(CM cost ${m['cm_cost']} vs PM cost ${m['pm_cost']})."
                        ),
                        "expected_impact": f"Saves ~${m['cm_cost'] - m['pm_cost']:.0f} direct repair cost and avoids 2.5h+ unplanned downtime.",
                        "urgency_score": round(urgency, 3),
                    }
                )

        return proposals
