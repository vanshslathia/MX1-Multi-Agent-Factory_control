from typing import Any, Dict, List
from app.agents.agent_tools import CLAUDE_COORDINATOR_TOOL, get_machine_status, get_order_queue
from app.agents.claude_adapter import ClaudeAdapter
from app.services.ollama import COORDINATOR_VOTES, Qwen, SOURCE
from app.agents.maintenance_agent import MaintenanceAgent
from app.agents.materials_agent import MaterialsAgent
from app.agents.quality_agent import QualityAgent
from app.agents.scheduling_agent import SchedulingAgent
from app.simulator.simulation_engine import SimulationEngine


class CoordinatorAgent:
    agent_name = "Coordinator Agent"
    responsibility = (
        "Resolve cross-department conflicts across Maintenance, Quality, Scheduling, and Materials; "
        "optimize OTIF vs operational cost; enforce hard constraints; commit validated simulator actions."
    )
    system_prompt = (
        "You are the MX1 Factory Coordinator Agent. You receive proposals from Maintenance, Quality, Scheduling, "
        "and Materials agents. Identify conflicts (e.g., stopping a machine for PM vs finishing an urgent order, "
        "holding a lot vs due date, expediting vs holding cost). Approve the optimal feasible subset of actions "
        "and reject conflicting or suboptimal proposals with clear quantitative reasoning. "
        "Include tradeoff with itemized dollar estimates on every conflict_group decision. "
        "Only use conflict_group for actual conflicts."
    )

    def __init__(self, claude: ClaudeAdapter, *, qwen: Qwen | None = None):
        self.qwen = qwen
        self.claude = claude
        self.maintenance_agent = MaintenanceAgent(claude)
        self.quality_agent = QualityAgent(claude)
        self.scheduling_agent = SchedulingAgent(claude)
        self.materials_agent = MaterialsAgent(claude)

        self.latest_agent_status: Dict[str, Dict[str, Any]] = {}
        self._last_time = None
        self._evaluated: set[tuple] = set()
        self.proposals_log: List[Dict[str, Any]] = []
        self.decisions_log: List[Dict[str, Any]] = []

    def tick(self, engine: SimulationEngine, use_claude_api: bool = False) -> None:
        now = round(float(engine.env.now), 2)
        if use_claude_api and self.qwen:
            raise ValueError("Choose one reasoning provider.")
        reasoning_source = SOURCE if self.qwen else ("claude_api" if use_claude_api else "local_policy_fallback")

        if self._last_time != now:
            self._last_time = now
            self._evaluated.clear()
        all_proposals: List[Dict[str, Any]] = []
        specialists = [
            self.maintenance_agent,
            self.quality_agent,
            self.scheduling_agent,
            self.materials_agent,
        ]
        for ag in specialists:
            ag_props = ag.analyze(engine, use_claude_api=use_claude_api)
            # Several shocks can share a timestamp. Do not count unchanged proposals twice.
            fresh = []
            for proposal in ag_props:
                identity = (ag.agent_name, proposal["proposed_action"], str(proposal["action_params"]),
                            proposal["observation"])
                if identity not in self._evaluated:
                    fresh.append(proposal)
                    self._evaluated.add(identity)
            ag_props = fresh
            if self.qwen and fresh:
                # Local analysis scopes the allowed tools to this specialist's own evidence.
                votes = self.qwen.choose(ag.agent_name, [self._candidate(p) for p in fresh])
                for p, vote in zip(fresh, votes, strict=True):
                    p["reasoning_source"] = SOURCE
                    p["factory_state_summary"] = {**p["factory_state_summary"], "specialist_vote": vote,
                                                  "model_digest": self.qwen.digest}
                    p["reason"] = f"Qwen3 specialist vote: {vote}. Candidate basis: {p['reason']}"
            all_proposals.extend(ag_props)
            self.latest_agent_status[ag.agent_name] = {
                "agent_name": ag.agent_name,
                "responsibility": ag.responsibility,
                "status": "Active" if ag_props else "Monitoring",
                "reasoning_source": reasoning_source,
                "latest_observation": ag_props[0]["observation"] if ag_props else f"Nominal operations observed at {now:.1f}h.",
                "latest_proposal": ag_props[0]["proposed_action"] if ag_props else "No action needed",
                "proposal_count": len(ag_props),
                "last_updated_hr": now,
            }

        if not all_proposals:
            self.latest_agent_status[self.agent_name] = {
                "agent_name": self.agent_name,
                "responsibility": self.responsibility,
                "status": "Monitoring",
                "reasoning_source": reasoning_source,
                "latest_observation": f"All 4 agents report nominal state at {now:.1f}h.",
                "latest_proposal": "No coordination conflict",
                "proposal_count": 0,
                "last_updated_hr": now,
            }
            return

        # Fully validate the entire tick before logging or executing any action.
        if self.qwen:
            decisions_spec = self._decide_with_qwen(engine, all_proposals, now)
        elif use_claude_api:
            decisions_spec = self._decide_with_claude(engine, all_proposals, now)
        else:
            decisions_spec = self._resolve_conflicts_policy(engine, all_proposals, now)

        # Persist proposals
        base_idx = len(self.proposals_log)
        for idx, p in enumerate(all_proposals):
            self.proposals_log.append({"proposal_idx": base_idx + idx, "timestamp_hr": now, **p})

        accepted_count = 0
        rejected_count = 0
        latest_coord_reason = ""

        for d in decisions_spec:
            p_idx = d["proposal_index"]
            if p_idx < 0 or p_idx >= len(all_proposals):
                continue
            prop = all_proposals[p_idx]
            decision_status = d["decision_status"]
            coord_reason = d["coordinator_reason"]
            conflict_group = d.get("conflict_group")
            latest_coord_reason = coord_reason
            tradeoff = d.get("tradeoff") if conflict_group else None
            if tradeoff:
                # Persist the evaluated inputs with the matching proposal for later replay.
                saved = self.proposals_log[base_idx + p_idx]
                saved["factory_state_summary"] = {**saved["factory_state_summary"], "tradeoff": tradeoff}


            validation_passed = True
            validation_msg = "Rejected by Coordinator prior to execution"
            actual_outcome = "Proposal not executed."

            if decision_status == "accepted":
                ok, msg = engine.validate_and_execute_action(
                    prop["agent_name"], prop["proposed_action"], prop["action_params"]
                )
                validation_passed = ok
                validation_msg = msg
                if ok:
                    accepted_count += 1
                    actual_outcome = f"Executed successfully at {now:.2f}h: {msg}"
                else:
                    # Hard constraint or permission validation rejected it!
                    decision_status = "rejected"
                    rejected_count += 1
                    coord_reason = f"{coord_reason} | Blocked by simulator validator: {msg}"
                    actual_outcome = f"Simulator validation blocked action: {msg}"
            else:
                rejected_count += 1

            self.decisions_log.append(
                {
                    "proposal_idx": base_idx + p_idx,
                    "timestamp_hr": now,
                    "agent_name": prop["agent_name"],
                    "proposed_action": prop["proposed_action"],
                    "action_params": prop["action_params"],
                    "decision_status": decision_status,
                    "coordinator_reason": coord_reason,
                    "validation_passed": validation_passed,
                    "validation_message": validation_msg,
                    "actual_outcome": actual_outcome,
                    "conflict_group": conflict_group,
                    "tradeoff": tradeoff,
                    "reasoning_source": reasoning_source,
                    "observation": prop["observation"],
                    "expected_impact": prop["expected_impact"],
                }
            )

        self.latest_agent_status[self.agent_name] = {
            "agent_name": self.agent_name,
            "responsibility": self.responsibility,
            "status": "Coordinating",
            "reasoning_source": reasoning_source,
            "latest_observation": f"Evaluated {len(all_proposals)} proposals ({accepted_count} accepted, {rejected_count} rejected) at {now:.1f}h.",
            "latest_proposal": f"Approved {accepted_count} / Rejected {rejected_count}",
            "reasoning_summary": latest_coord_reason,
            "proposal_count": len(all_proposals),
            "last_updated_hr": now,
        }

    @staticmethod
    def _candidate(p):
        return {"tool": p["proposed_action"], "observed": p["observation"][:180],
                "args": {k: str(v)[:64] for k, v in p["action_params"].items() if k != "reason"},
                "urgency": p["urgency_score"]}

    def _decide_with_qwen(self, engine, proposals, now):
        # Reuse simulator-priced options. No policy verdict or suggested winner goes to Qwen.
        estimates = self._resolve_conflicts_policy(engine, proposals, now)
        choices = []
        for p, estimate in zip(proposals, estimates, strict=True):
            candidate = {**self._candidate(p), "specialist": p["factory_state_summary"]["specialist_vote"]}
            if "tradeoff" in estimate:
                for key in ("a", "b"):
                    option = estimate["tradeoff"][key]
                    candidate[key.upper()] = [option["label"][:80], option["total"]]
            choices.append(candidate)

        votes = self.qwen.choose(self.agent_name, choices, coordinator=True)
        decisions = []
        for i, (vote, estimate) in enumerate(zip(votes, estimates, strict=True)):
            approved, purpose = COORDINATOR_VOTES[vote]
            specialist = choices[i]["specialist"]
            action = "approve" if approved else "defer"
            reason = f"Qwen3 specialist: {specialist}. Qwen3 Coordinator: {action} to {purpose}."
            decision = {"proposal_index": i, "decision_status": "accepted" if approved else "rejected"}
            if "tradeoff" in estimate:
                tradeoff = {**estimate["tradeoff"], "winner": "a" if approved else "b"}
                decision.update(conflict_group=estimate["conflict_group"], tradeoff=tradeoff)
                reason += f" A costs ${tradeoff['a']['total']:,.2f} vs B ${tradeoff['b']['total']:,.2f}."
            decision["coordinator_reason"] = reason
            decisions.append(decision)
        return decisions

    def _decide_with_claude(
        self, engine: SimulationEngine, proposals: List[Dict[str, Any]], now: float
    ) -> List[Dict[str, Any]]:
        payload = {
            "sim_time_hr": now,
            "machines": get_machine_status(engine),
            "open_orders": get_order_queue(engine)[:12],
            "proposals": [
                {
                    "proposal_index": i,
                    "agent_name": p["agent_name"],
                    "proposed_action": p["proposed_action"],
                    "action_params": p["action_params"],
                    "reason": p["reason"],
                    "urgency_score": p["urgency_score"],
                }
                for i, p in enumerate(proposals)
            ],
        }
        res = self.claude.call_with_tool(self.system_prompt, payload, CLAUDE_COORDINATOR_TOOL)
        return (res or {}).get("decisions", [])

    def _resolve_conflicts_policy(
        self, engine: SimulationEngine, proposals: List[Dict[str, Any]], now: float
    ) -> List[Dict[str, Any]]:
        decisions: List[Dict[str, Any]] = []
        shift = engine.factory.current_shift(now)
        rate = shift["hourly_rate_multiplier"]
        duration_factor = 1.15 if shift["maintenance_techs_available"] <= 1 else 1

        def option(label, **items):
            costs = {key.replace("_", " "): round(value, 2) for key, value in items.items()}
            return {"label": label, "costs": costs, "total": round(sum(costs.values()), 2)}

        def conflict(index, subject, a, b, accept, reason):
            decisions.append({
                "proposal_index": index, "decision_status": "accepted" if accept else "rejected",
                "conflict_group": f"CONFLICT-{subject}-T{now:g}-{len(self.decisions_log) + index}",
                "tradeoff": {"a": a, "b": b, "winner": "a" if accept else "b"},
                "coordinator_reason": reason,
            })

        for idx, prop in enumerate(proposals):
            action, params = prop["proposed_action"], prop["action_params"]
            if action == "schedule_maintenance":
                mid = params.get("machine_id")
                m = engine.factory.machines.get(mid)
                order = engine.factory.orders.get(m.current_job) if m else None
                if order:
                    pm_hours = m.preventive_maintenance_duration_hr * duration_factor
                    cm_hours = m.corrective_maintenance_duration_hr * duration_factor
                    risk = m.failure_probability
                    route = order.active_route()[order.current_stage_idx:]
                    remaining = sum(engine.factory.machines[i].base_processing_time_min_per_unit *
                                    (1 - m.current_job_progress_pct / 100 if i == mid else 1)
                                    for i in route) * order.cycle_time_multiplier * order.quantity / 60
                    slack = order.due_time_hr - now - remaining
                    late = max(0, pm_hours - max(0, slack)) * order.late_penalty_per_hr
                    a = option(f"Service {mid} at batch boundary", PM=m.pm_cost * rate,
                               downtime=pm_hours * m.downtime_cost_per_hr, extra_lateness=late)
                    b = option(f"Defer for {order.order_id}", expected_repair=risk * m.cm_cost * rate,
                               expected_downtime=risk * cm_hours * m.downtime_cost_per_hr)
                    critical = risk >= 0.30 or m.operating_condition.tool_wear_min >= 165
                    accept = critical or a["total"] <= b["total"]
                    rule = "Reliability threshold reached (30% risk or 165 min wear)." if critical else "Lower estimated cost wins, with ties favoring service."
                    conflict(idx, f"{mid}-{order.order_id}", a, b, accept,
                             f"{mid} on {order.order_id} has {slack:.2f}h estimated slack, "
                             f"{risk:.2%} failure risk and {m.operating_condition.tool_wear_min:.1f} min wear. "
                             f"Risk weights repair and downtime. {rule}")
                    continue

            if action == "hold_production_lot":
                oid = params.get("order_id")
                order = engine.factory.orders.get(oid)
                if order and order.priority == "Urgent" and order.defective_qty == 0 and order.lot_status == "Not Inspected":
                    inspection = (95 if order.extra_inspection_requested or any(
                        p["proposed_action"] == "request_quality_inspection" and p["action_params"].get("order_id") == oid
                        for p in proposals) else 45) * rate
                    slack = order.due_time_hr - now - order.estimated_processing_hr(engine.factory.machines)
                    extra = max(0, 0.4 - max(slack, 0)) * order.late_penalty_per_hr
                    a = option("Preemptive hold", inspection=inspection, delay_exposure=extra)
                    b = option("Inspect first", inspection=inspection)
                    conflict(idx, f"QA-{oid}", a, b, False,
                             f"{oid} has no confirmed defects. Avoid a minimum 0.4h hold. "
                             "Mandatory inspection and the full-quantity dispatch check still apply.")
                    continue

            if action == "request_replenishment" and params.get("expedited"):
                mat = engine.factory.inventory.materials.get(params.get("material_id"))
                if mat and mat.available > mat.reorder_level * 0.9:
                    sup = engine.factory.inventory.suppliers[mat.supplier_id]
                    a = option("Expedite now", stock=params["quantity"] * mat.unit_cost,
                               surcharge=sup["expedite_surcharge"])
                    b = option("Defer purchase", immediate_spend=0)
                    conflict(idx, f"MAT-{mat.material_id}", a, b, False,
                             f"{mat.material_id} stock exceeds 90% of the reorder level. "
                             "Reassess next tick. Deferred spend is not a saving.")
                    continue

            decisions.append({"proposal_index": idx, "decision_status": "accepted",
                              "coordinator_reason": f"Approved {prop['agent_name']} proposal ({action}). {prop['reason']}"})
        return decisions
