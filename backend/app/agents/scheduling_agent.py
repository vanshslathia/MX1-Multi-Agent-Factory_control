from typing import Any, Dict, List
from app.agents.agent_tools import CLAUDE_PROPOSAL_TOOL, get_machine_status, get_order_queue
from app.agents.claude_adapter import ClaudeAdapter
from app.simulator.simulation_engine import SimulationEngine


class SchedulingAgent:
    agent_name = "Scheduling Agent"
    responsibility = "Protect OTIF delivery commitments, prioritize at-risk orders, balance lines, and dispatch finished lots."
    system_prompt = (
        "You are the MX1 Production Scheduling Agent. Monitor order due dates, slack time, line congestion, "
        "and ready-to-dispatch lots. Propose dispatch_order for finished verified lots, prioritize_order for tight-slack "
        "orders, and reschedule_order to balance between Line A and Line B. "
        "Permitted actions: prioritize_order, reschedule_order, dispatch_order."
    )

    def __init__(self, claude: ClaudeAdapter):
        self.claude = claude

    def analyze(self, engine: SimulationEngine, use_claude_api: bool = False) -> List[Dict[str, Any]]:
        queue = get_order_queue(engine)
        machines = get_machine_status(engine)
        now = round(float(engine.env.now), 2)
        summary = {
            "sim_time_hr": now,
            "open_orders": len(queue),
            "ready_to_dispatch": sum(1 for o in queue if o["status"] == "Ready to Dispatch"),
            "unavailable_machines": [m["machine_id"] for m in machines if m["status"] in ("Breakdown", "Under Maintenance", "Safety Lockout")],
        }

        if use_claude_api:
            res = self.claude.call_with_tool(
                self.system_prompt,
                {"sim_time_hr": now, "order_queue": queue[:16], "machines": machines},
                CLAUDE_PROPOSAL_TOOL,
            )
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

        # 1. Dispatch all verified Ready to Dispatch orders immediately
        for o in queue:
            if o["status"] == "Ready to Dispatch":
                proposals.append(
                    {
                        "agent_name": self.agent_name,
                        "reasoning_source": "local_policy_fallback",
                        "factory_state_summary": summary,
                        "observation": f"Order {o['order_id']} ({o['priority']}) is Ready to Dispatch (lot={o['lot_status']}, due={o['due_time_hr']}h).",
                        "proposed_action": "dispatch_order",
                        "action_params": {"order_id": o["order_id"]},
                        "reason": "Order passed QA and fulfills full quantity; immediate dispatch maximizes OTIF.",
                        "expected_impact": f"Completes {o['order_id']} before {o['due_time_hr']}h deadline.",
                        "urgency_score": 0.92,
                    }
                )

        # 2. Compute line backlog and machine availability
        line_backlog: Dict[str, float] = {"LINE-A": 0.0, "LINE-B": 0.0}
        line_down: Dict[str, bool] = {"LINE-A": False, "LINE-B": False}
        for m in machines:
            if m["status"] in ("Breakdown", "Under Maintenance", "Safety Lockout"):
                line_down[m["production_line"]] = True
        for o in queue:
            if o["status"] in ("Queued", "In Progress"):
                line_backlog[o["assigned_line"]] = line_backlog.get(o["assigned_line"], 0.0) + o["estimated_processing_hr"]

        # 3. Reroute tight-slack queued orders if assigned line is congested/down and alternate line is healthier
        for o in queue:
            if o["status"] != "Queued" or o["reschedule_count"] >= 2:
                continue
            cur_line = o["assigned_line"]
            alt_line = o.get("alternate_line")
            if alt_line and alt_line != cur_line:
                cur_load = line_backlog.get(cur_line, 0.0) + (6.0 if line_down.get(cur_line) else 0.0)
                alt_load = line_backlog.get(alt_line, 0.0) + (6.0 if line_down.get(alt_line) else 0.0)
                if (line_down.get(cur_line) and not line_down.get(alt_line)) or (cur_load - alt_load > 2.5 and o["slack_hr"] < 8.0):
                    proposals.append(
                        {
                            "agent_name": self.agent_name,
                            "reasoning_source": "local_policy_fallback",
                            "factory_state_summary": summary,
                            "observation": f"{o['order_id']} (slack={o['slack_hr']}h) is queued on {cur_line} (load={cur_load:.1f}h) while {alt_line} has load={alt_load:.1f}h.",
                            "proposed_action": "reschedule_order",
                            "action_params": {"order_id": o["order_id"], "target_line": alt_line},
                            "reason": f"Balancing {o['order_id']} to {alt_line} avoids bottleneck/downtime on {cur_line}.",
                            "expected_impact": "Reduces expected completion time and protects OTIF.",
                            "urgency_score": 0.78,
                        }
                    )
                    line_backlog[cur_line] -= o["estimated_processing_hr"]
                    line_backlog[alt_line] += o["estimated_processing_hr"]
                    continue

            # Prioritize urgent or low-slack orders not yet boosted
            if o["slack_hr"] < 3.5 and o["priority_rank"] < 6:
                proposals.append(
                    {
                        "agent_name": self.agent_name,
                        "reasoning_source": "local_policy_fallback",
                        "factory_state_summary": summary,
                        "observation": f"{o['order_id']} ({o['priority']}) has tight slack ({o['slack_hr']}h) ahead of due date {o['due_time_hr']}h.",
                        "proposed_action": "prioritize_order",
                        "action_params": {"order_id": o["order_id"], "boost": 3},
                        "reason": f"Elevating queue priority prevents ${o['late_penalty_per_hr']}/hr late delivery penalty.",
                        "expected_impact": "Advances order ahead of slack-rich lower priority jobs.",
                        "urgency_score": 0.81,
                    }
                )

        return proposals
