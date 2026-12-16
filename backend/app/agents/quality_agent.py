from typing import Any, Dict, List
from app.agents.agent_tools import CLAUDE_PROPOSAL_TOOL, get_quality_report
from app.agents.claude_adapter import ClaudeAdapter
from app.simulator.simulation_engine import SimulationEngine


class QualityAgent:
    agent_name = "Quality Agent"
    responsibility = "Monitor defect trends, hold high-risk lots, order targeted inspections, and release verified batches."
    system_prompt = (
        "You are the MX1 Quality Agent. Monitor inspection defect rates, degraded machines, and held production lots. "
        "Protect customers from defective dispatches while releasing reworked lots promptly once verified. "
        "Permitted actions: hold_production_lot, request_quality_inspection, release_production_lot."
    )

    def __init__(self, claude: ClaudeAdapter):
        self.claude = claude

    def analyze(self, engine: SimulationEngine, use_claude_api: bool = False) -> List[Dict[str, Any]]:
        report = get_quality_report(engine)
        now = report["sim_time_hr"]
        summary = {
            "sim_time_hr": now,
            "overall_defect_rate_pct": report["overall_defect_rate_pct"],
            "held_count": len(report["held_orders"]),
            "degraded_machines": [m["machine_id"] for m in report["degraded_machines"]],
        }

        if use_claude_api:
            res = self.claude.call_with_tool(self.system_prompt, report, CLAUDE_PROPOSAL_TOOL)
            return [
                {
                    **p,
                    "agent_name": self.agent_name,
                    "reasoning_source": "claude_api",
                    "factory_state_summary": summary,
                }
                for p in (res or {}).get("proposals", [])
            ]

        proposals: List[Dict[str, Any]] = []

        # 1. Release held lots after targeted rework & verification so OTIF isn't stalled indefinitely
        for ho in report["held_orders"]:
            oid = ho["order_id"]
            completed_at = ho.get("completed_at_hr") or now
            if (now - completed_at) >= 0.4:
                proposals.append(
                    {
                        "agent_name": self.agent_name,
                        "reasoning_source": "local_policy_fallback",
                        "factory_state_summary": summary,
                        "observation": f"Order {oid} is on Quality Hold ({ho['defective_qty']}/{ho['quantity']} defective units detected).",
                        "proposed_action": "release_production_lot",
                        "action_params": {"order_id": oid, "rework_completed": True},
                        "reason": "Targeted rework and 100% QA verification complete; lot now meets zero-defect dispatch standard.",
                        "expected_impact": f"Unblocks {oid} for immediate dispatch toward {ho['due_time_hr']}h deadline.",
                        "urgency_score": 0.88,
                    }
                )

        # 2. Request targeted extra inspection when active jobs run on degraded machines
        degraded_ids = {m["machine_id"]: m for m in report["degraded_machines"]}
        for mid, dm in degraded_ids.items():
            job_id = dm.get("current_job")
            if job_id and job_id in engine.factory.orders:
                order = engine.factory.orders[job_id]
                if not order.extra_inspection_requested and order.status == "In Progress":
                    proposals.append(
                        {
                            "agent_name": self.agent_name,
                            "reasoning_source": "local_policy_fallback",
                            "factory_state_summary": summary,
                            "observation": f"Order {job_id} is running on degraded {mid} (health={dm['health_score']}%).",
                            "proposed_action": "request_quality_inspection",
                            "action_params": {"order_id": job_id},
                            "reason": f"Degraded machine {mid} elevates defect probability; early inline QA prevents scrap escalation.",
                            "expected_impact": "Flags batch for strict QA screening before dispatch.",
                            "urgency_score": 0.72,
                        }
                    )

        # 3. Hold lot if a machine drops critically low (<38% health) while running high-tier product
        for mid, dm in degraded_ids.items():
            job_id = dm.get("current_job")
            if dm["health_score"] < 38.0 and job_id and job_id in engine.factory.orders:
                order = engine.factory.orders[job_id]
                if order.quality_tier == "H" and order.lot_status == "Not Inspected":
                    proposals.append(
                        {
                            "agent_name": self.agent_name,
                            "reasoning_source": "local_policy_fallback",
                            "factory_state_summary": summary,
                            "observation": f"High-precision order {job_id} (Tier H) exposed to critical health on {mid} ({dm['health_score']}%).",
                            "proposed_action": "hold_production_lot",
                            "action_params": {"order_id": job_id, "reason": f"Critical wear on {mid} during Tier-H batch"},
                            "reason": "Prevent potentially defective high-tier actuators/sensors from entering dispatch.",
                            "expected_impact": "Enforces zero-defect containment until QA inspection clears lot.",
                            "urgency_score": 0.84,
                        }
                    )

        return proposals
