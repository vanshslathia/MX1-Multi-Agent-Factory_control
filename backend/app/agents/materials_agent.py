from typing import Any, Dict, List
from app.agents.agent_tools import CLAUDE_PROPOSAL_TOOL, get_inventory_status
from app.agents.claude_adapter import ClaudeAdapter
from app.simulator.simulation_engine import SimulationEngine


class MaterialsAgent:
    agent_name = "Materials Agent"
    responsibility = "Prevent raw material stockouts, reserve stock for priority orders, and optimize replenishment timing."
    system_prompt = (
        "You are the MX1 Materials Agent. Monitor raw material on-hand, reserved, incoming POs, and upcoming BOM demand. "
        "Propose reserve_material for critical orders and request_replenishment (standard or expedited when urgent orders "
        "face imminent stockout). Permitted actions: reserve_material, request_replenishment."
    )

    def __init__(self, claude: ClaudeAdapter):
        self.claude = claude

    def analyze(self, engine: SimulationEngine, use_claude_api: bool = False) -> List[Dict[str, Any]]:
        inv = get_inventory_status(engine)
        now = inv["sim_time_hr"]
        mats = inv["materials"]
        summary = {
            "sim_time_hr": now,
            "below_reorder": [mid for mid, m in mats.items() if m["below_reorder"]],
            "shortages": {mid: m["shortage_events"] for mid, m in mats.items() if m["shortage_events"] > 0},
        }

        if use_claude_api:
            res = self.claude.call_with_tool(self.system_prompt, inv, CLAUDE_PROPOSAL_TOOL)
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

        # 1. MRP demand-aware replenishment for unreserved orders inside the forecast window
        all_remaining = [
            o for o in engine.planning_orders()
            if o.status in ("Pending", "Queued") and not o.materials_reserved
        ]
        total_remaining_demand: Dict[str, float] = {}
        urgent_mat_shortage: set[str] = set()
        for o in all_remaining:
            for b in o.bom:
                mid = b["material_id"]
                need = b["qty_per_unit"] * o.quantity
                total_remaining_demand[mid] = total_remaining_demand.get(mid, 0.0) + need
                if o.priority in ("Urgent", "High") and (o.due_time_hr - now) <= 10.0 and mats[mid]["available"] < need:
                    urgent_mat_shortage.add(mid)

        for mid, m in mats.items():
            rem_demand = total_remaining_demand.get(mid, 0.0)
            shortfall = rem_demand - (m["available"] + m["incoming_po_qty"])
            has_open_po = len(m["open_pos"]) > 0
            if (shortfall > 0.5 or mid in urgent_mat_shortage) and not has_open_po:
                # Order right-sized MRP batch instead of blind over-ordering near end of schedule
                order_qty = round(min(m["reorder_quantity"], max(shortfall * 1.05, 30.0)), 1)
                expedite = mid in urgent_mat_shortage or (m["available"] < 20.0 and shortfall > 10.0)
                proposals.append(
                    {
                        "agent_name": self.agent_name,
                        "reasoning_source": "local_policy_fallback",
                        "factory_state_summary": summary,
                        "observation": (
                            f"{mid} available={m['available']} {m['unit']}, incoming={m['incoming_po_qty']}, "
                            f"remaining_schedule_demand={rem_demand:.1f}."
                        ),
                        "proposed_action": "request_replenishment",
                        "action_params": {
                            "material_id": mid,
                            "quantity": order_qty,
                            "expedited": expedite,
                        },
                        "reason": (
                            f"MRP shortfall of {max(0.0, shortfall):.1f} {m['unit']} detected; "
                            f"{'expedited PO protects urgent OTIF' if expedite else 'right-sized PO minimizes holding & procurement waste'}."
                        ),
                        "expected_impact": f"Replenishes +{order_qty} {m['unit']} of {mid}.",
                        "urgency_score": 0.9 if expedite else 0.7,
                    }
                )

        # 2. Reserve materials first for Urgent/High orders so low-priority orders don't consume scarce stock
        for o in inv["unreserved_queued_orders"]:
            if o["priority"] in ("Urgent", "High"):
                can_cover = all(
                    mats[b["material_id"]]["available"] >= b["qty_per_unit"] * o["quantity"]
                    for b in o["bom"]
                )
                if can_cover:
                    proposals.append(
                        {
                            "agent_name": self.agent_name,
                            "reasoning_source": "local_policy_fallback",
                            "factory_state_summary": summary,
                            "observation": f"Urgent/High order {o['order_id']} awaits BOM material reservation (due {o['due_time_hr']}h).",
                            "proposed_action": "reserve_material",
                            "action_params": {"order_id": o["order_id"]},
                            "reason": "Locking BOM stock for high-priority order prevents lower-priority jobs from causing stockouts.",
                            "expected_impact": f"Guarantees material availability for {o['order_id']}.",
                            "urgency_score": 0.85,
                        }
                    )

        return proposals
