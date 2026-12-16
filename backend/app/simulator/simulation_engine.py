import math
from typing import Any, Callable, Dict, List, Optional
import numpy as np
import simpy

from app.simulator.events import SimEvent
from app.simulator.factory import FactoryState, OrderState, build_initial_factory_state, make_order
from app.simulator.machine import MachineState


# Strict backend-enforced tool permissions per agent
AGENT_TOOL_PERMISSIONS: Dict[str, set[str]] = {
    "Maintenance Agent": {
        "schedule_maintenance",
        "request_emergency_maintenance",
        "trigger_safety_lockout",
    },
    "Quality Agent": {
        "hold_production_lot",
        "request_quality_inspection",
        "release_production_lot",
    },
    "Scheduling Agent": {
        "prioritize_order",
        "reschedule_order",
        "dispatch_order",
    },
    "Materials Agent": {
        "reserve_material",
        "request_replenishment",
    },
    "Coordinator Agent": {
        "schedule_maintenance",
        "request_emergency_maintenance",
        "trigger_safety_lockout",
        "hold_production_lot",
        "request_quality_inspection",
        "release_production_lot",
        "prioritize_order",
        "reschedule_order",
        "dispatch_order",
        "reserve_material",
        "request_replenishment",
    },
    "Rule-Based Controller": {
        "request_emergency_maintenance",
        "schedule_maintenance",
        "request_quality_inspection",
        "release_production_lot",
        "reserve_material",
        "request_replenishment",
        "dispatch_order",
    },
}


class SimulationEngine:
    def __init__(
        self,
        run_id: str,
        seed: int,
        mode: str = "ai_multi_agent",
        horizon_hours: float = 48.0,
        machine_overrides: Optional[Dict[str, Dict[str, Any]]] = None,
        controller_callback: Optional[Callable[["SimulationEngine"], None]] = None,
        factory_config: Optional[Dict[str, Any]] = None,
        order_book: Optional[List[Dict[str, Any]]] = None,
        forecast_hours: float = math.inf,
    ):
        self.run_id = run_id
        self.seed = seed
        self.mode = mode  # ai_multi_agent | claude_live | rule_based
        self.horizon_hours = horizon_hours
        self.controller_callback = controller_callback

        # Isolated seeded RNG streams for reproducibility and fair paired comparison
        self.machine_rng = np.random.Generator(np.random.PCG64(seed * 1009 + 11))
        self.quality_rng = np.random.Generator(np.random.PCG64(seed * 1009 + 23))
        self.supply_rng = np.random.Generator(np.random.PCG64(seed * 1009 + 37))

        self.factory: FactoryState = build_initial_factory_state(machine_overrides, factory_config, order_book)
        self.forecast_hours = forecast_hours
        self.env = simpy.Environment()

        # SimPy resources
        self.machine_resources: Dict[str, simpy.Resource] = {
            mid: simpy.Resource(self.env, capacity=1) for mid in self.factory.machines
        }
        self.maintenance_crew = simpy.Resource(self.env, capacity=2)
        self.qa_inspectors = simpy.Resource(self.env, capacity=2)

        # Dispatch mode: FIFO for baseline, slack+priority for AI
        self.dispatch_policy: str = "fifo" if mode == "rule_based" else "priority_slack"

        # Operational logs & costs
        self._last_blocks: Dict[str, Dict[str, Any]] = {}
        self.timeline: List[Dict[str, Any]] = []
        self.disruptions: List[Dict[str, Any]] = []
        self.active_breakdowns: set[str] = set()
        self.events: List[SimEvent] = []
        self.maintenance_records: List[Dict[str, Any]] = []
        self.quality_inspections: List[Dict[str, Any]] = []
        self.telemetry_history: List[Dict[str, Any]] = []
        self.rejected_actions: List[Dict[str, Any]] = []

        self.total_maintenance_cost: float = 0.0
        self.total_downtime_cost: float = 0.0
        self.total_inspection_cost: float = 0.0
        self.total_scrap_rework_cost: float = 0.0
        self.constraint_failures: set[tuple[str, str]] = set()
        self.completed_units_total: int = 0
        self.defective_units_total: int = 0

        # Track per-machine PM scheduling
        self.pending_pm_machines: set[str] = set()
        self.active_maintenance_machines: set[str] = set()
        self.last_tick_processed_hr: float = -1.0

        # Initialize SimPy processes
        self._setup_processes()

    @property
    def hard_constraint_violations(self) -> int:
        return len(self.constraint_failures)

    def audit_constraints(self):
        """Count distinct observed breaches, never proposals stopped by validation."""
        for mat in self.factory.inventory.materials.values():
            if mat.on_hand < -1e-6 or mat.reserved > mat.on_hand + 1e-6:
                self.constraint_failures.add(("stock", mat.material_id))
        for order in self.factory.orders.values():
            if order.started_at_hr is not None and not order.materials_consumed:
                self.constraint_failures.add(("materials", order.order_id))
            if order.status == "Dispatched" and (order.lot_status not in ("Passed", "Released")
                                                or order.good_qty < order.quantity):
                self.constraint_failures.add(("dispatch", order.order_id))
        for machine in self.factory.machines.values():
            if machine.current_job and not machine.can_process_job()[0]:
                self.constraint_failures.add(("unavailable", machine.machine_id))

    def _start_block(self, mid, kind, order_id=None, failure_mode=None):
        block = {"machine_id": mid, "kind": kind, "order_id": order_id, "failure_mode": failure_mode,
                 "start": float(self.env.now), "end": None}
        self.timeline.append(block)
        self._last_blocks[mid] = block
        return block

    def open_pos(self):
        return sorted((po for mat in self.factory.inventory.materials.values()
                       for po in mat.open_pos if not po.delivered), key=lambda po: po.expected_arrival_hr)

    def spike_available(self):
        m = self.factory.machines.get("M2")
        return bool(m and m.current_job and m.can_process_job()[0] and "M2" not in self.pending_pm_machines
                    and "M2" not in self.active_maintenance_machines)

    def inject(self, kind: str, po_id: Optional[str] = None):
        now = float(self.env.now)
        if now <= 0 or now >= self.horizon_hours:
            raise ValueError("Reset Interactive to inject into an unfinished run.")
        details = {}
        if kind == "m2_spike":
            if not self.spike_available():
                raise ValueError("Wait for M2 to process a batch without pending maintenance.")
            m = self.factory.machines["M2"]
            cond = m.operating_condition
            cond.tool_wear_min = max(178.0, cond.tool_wear_min + 10)
            cond.air_temp_k = max(cond.air_temp_k, cond.process_temp_k - 7.5)
            m.health_score = min(31.0, m.health_score)
            m.degradation_level = 100 - m.health_score
            m.compute_failure_probability()
            m.status = "Degraded"
            m.active_alerts.append("Injected thermal and wear spike")
            details = {"machine_id": "M2", "order_id": m.current_job}
            message = f"M2 thermal and wear spike during {m.current_job}. Failure risk {m.failure_probability:.1%}."
        elif kind == "rush_order":
            prod = next(iter(self.factory.products_map.values()))
            n = 1
            while f"RUSH-{n:03}" in self.factory.orders:
                n += 1
            oid = f"RUSH-{n:03}"
            order = make_order(dict(order_id=oid, product_id=prod["product_id"], quantity=10,
                                    priority="Urgent", assigned_line=prod["preferred_line"],
                                    arrival_time_hr=now, due_time_hr=now + 4, customer="Rush account"), prod)
            order.status = "Queued"
            self.factory.orders[oid] = order
            details = {"order_id": oid}
            message = f"{oid} queued on {order.assigned_line}, 10 × {order.product_id} due at {now+4:g}h."
        elif kind == "po_delay":
            po = next((p for p in self.open_pos() if p.po_id == po_id), None)
            if not po:
                raise ValueError("Select a purchase order still awaiting delivery.")
            po.expected_arrival_hr += 6
            details = {"material_id": po.material_id}
            message = f"{po.po_id} for {po.material_id} delayed 6h. New ETA {po.expected_arrival_hr:.2f}h."
        else:
            raise ValueError("Unknown disruption.")
        self.disruptions.append({"kind": kind, "time": now, "message": message})
        self.log_event("disruption", message, severity="warning", payload={"kind": kind, "po_id": po_id}, **details)
        if self.controller_callback:
            self.controller_callback(self)

    def _setup_processes(self) -> None:
        self.env.process(self._order_arrival_process())
        for line_id in self.factory.lines:
            self.env.process(self._line_production_process(line_id))
        self.env.process(self._hourly_telemetry_and_holding_process())

    def log_event(
        self,
        event_type: str,
        message: str,
        severity: str = "info",
        machine_id: Optional[str] = None,
        order_id: Optional[str] = None,
        material_id: Optional[str] = None,
        payload: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.events.append(
            SimEvent(
                timestamp_hr=float(self.env.now),
                event_type=event_type,
                message=message,
                severity=severity,
                machine_id=machine_id,
                order_id=order_id,
                material_id=material_id,
                payload=payload or {},
            )
        )

    def planning_orders(self):
        cutoff = self.env.now + self.forecast_hours
        return (o for o in self.factory.orders.values() if o.arrival_time_hr <= cutoff)

    def _order_arrival_process(self):
        orders_sorted = sorted(self.factory.orders.values(), key=lambda o: (o.arrival_time_hr, o.order_id))
        for order in orders_sorted:
            wait = max(0.0, order.arrival_time_hr - self.env.now)
            if wait > 0:
                yield self.env.timeout(wait)
            order.status = "Queued"
            self.log_event(
                "order_arrival",
                f"Order {order.order_id} ({order.product_id} x{order.quantity}, {order.priority}) arrived; due {order.due_time_hr:.1f}h.",
                order_id=order.order_id,
            )

    def _hourly_telemetry_and_holding_process(self):
        while True:
            self.factory.inventory.accrue_holding_cost(1.0)
            avg_health = sum(m.health_score for m in self.factory.machines.values()) / len(self.factory.machines)
            dispatched = sum(1 for o in self.factory.orders.values() if o.status == "Dispatched")
            on_time = sum(
                1
                for o in self.factory.orders.values()
                if o.status == "Dispatched" and (o.dispatched_at_hr or 9999) <= o.due_time_hr and o.good_qty >= o.quantity
            )
            running_otif = (on_time / dispatched * 100.0) if dispatched > 0 else 100.0
            self.telemetry_history.append(
                {
                    "time_hr": round(float(self.env.now), 1),
                    "avg_health": round(avg_health, 1),
                    "completed_units": self.completed_units_total,
                    "dispatched_orders": dispatched,
                    "running_otif_pct": round(running_otif, 1),
                    "breakdown_count": sum(m.breakdown_count for m in self.factory.machines.values()),
                }
            )
            yield self.env.timeout(1.0)

    def _select_next_order(self, line_id: str) -> Optional[OrderState]:
        candidates = [
            o
            for o in self.factory.orders.values()
            if o.assigned_line == line_id and o.status == "Queued" and o.lot_status != "Held"
        ]
        if not candidates:
            return None

        # Only pick orders whose route machines are NOT under Safety Lockout / Breakdown / Maintenance
        ready_candidates: List[OrderState] = []
        for o in candidates:
            route = o.active_route()
            if not route:
                continue
            if any(not self.factory.machines[mid].can_process_job()[0] for mid in route):
                continue
            if not o.materials_reserved:
                ok, _ = self.factory.inventory.reserve_for_order(o.order_id, o.bom, o.quantity)
                if ok:
                    o.materials_reserved = True
                else:
                    continue
            ready_candidates.append(o)

        if not ready_candidates:
            return None

        if self.dispatch_policy == "fifo":
            ready_candidates.sort(key=lambda o: (o.arrival_time_hr, o.order_id))
            return ready_candidates[0]

        # AI multi-agent slack + priority scoring
        now = float(self.env.now)

        def score(o: OrderState) -> tuple:
            est_hr = o.estimated_processing_hr(self.factory.machines)
            slack = o.due_time_hr - now - est_hr
            # Prioritize urgent & low-slack orders without starving overdue ones
            urgency_penalty = slack - (o.priority_rank * 2.2)
            return (urgency_penalty, -o.priority_rank, o.due_time_hr, o.order_id)

        ready_candidates.sort(key=score)
        return ready_candidates[0]

    def _line_production_process(self, line_id: str):
        while True:
            # First process any pending PM on machines of this line
            for mid in list(self.factory.lines[line_id].machine_ids):
                if mid in self.pending_pm_machines and mid not in self.active_maintenance_machines:
                    m = self.factory.machines[mid]
                    if m.status in ("Idle", "Degraded") and m.current_job is None:
                        self.pending_pm_machines.discard(mid)
                        self.env.process(self._run_maintenance(mid, "preventive", "Scheduled PM"))

            order = self._select_next_order(line_id)
            if not order:
                yield self.env.timeout(0.25)
                continue

            # Hard constraint check: materials must be reserved and consumable before starting
            if not order.materials_reserved:
                ok, _ = self.factory.inventory.reserve_for_order(order.order_id, order.bom, order.quantity)
                if not ok:
                    yield self.env.timeout(0.25)
                    continue
                order.materials_reserved = True

            if not order.materials_consumed:
                ok_c, msg_c = self.factory.inventory.consume_for_order(order.order_id)
                if not ok_c:
                    self.log_event("material_block", msg_c, severity="warning", order_id=order.order_id)
                    yield self.env.timeout(0.25)
                    continue
                order.materials_consumed = True

            order.status = "In Progress"
            if order.started_at_hr is None:
                order.started_at_hr = float(self.env.now)

            route = order.active_route()
            for idx, mid in enumerate(route):
                order.current_stage_idx = idx
                order.current_machine_id = mid
                yield from self._process_order_on_machine(order, mid)
                # If PM was requested for this machine, allow it right after finishing this job
                if mid in self.pending_pm_machines and mid not in self.active_maintenance_machines:
                    self.pending_pm_machines.discard(mid)
                    self.env.process(self._run_maintenance(mid, "preventive", "Post-job PM window"))

            order.current_machine_id = None
            yield from self._inspect_and_finalize_order(order)

    def _process_order_on_machine(self, order: OrderState, machine_id: str):
        machine = self.factory.machines[machine_id]
        nominals = self.factory.machine_nominals[machine_id]

        units_remaining = order.quantity
        total_units = order.quantity

        while units_remaining > 0:
            # Wait if machine is currently unavailable (Breakdown, Under Maintenance, Safety Lockout)
            can_run, reason = machine.can_process_job()
            if not can_run:
                machine.current_job = None
                yield self.env.timeout(0.25)
                continue

            with self.machine_resources[machine_id].request() as req:
                yield req
                can_run, reason = machine.can_process_job()
                if not can_run:
                    continue

                batch_units = min(units_remaining, 5)
                degraded_slowdown = 1.28 if machine.status == "Degraded" or machine.health_score < 55.0 else 1.0
                unit_time_hr = (machine.base_processing_time_min_per_unit * order.cycle_time_multiplier * degraded_slowdown) / 60.0
                step_hr = batch_units * unit_time_hr

                machine.status = "Degraded" if machine.health_score < 55.0 else "Running"
                machine.current_job = order.order_id
                machine.current_job_progress_pct = ((total_units - units_remaining) / total_units) * 100.0

                # Coalesce contiguous micro-batches, leaving real gaps for repairs.
                if (machine_id not in self._last_blocks
                        or self._last_blocks[machine_id]["order_id"] != order.order_id
                        or self._last_blocks[machine_id]["end"] != self.env.now):
                    block = self._start_block(machine_id, "production", order.order_id)
                else:
                    block = self._last_blocks[machine_id]
                    block["end"] = None
                yield self.env.timeout(step_hr)
                block["end"] = float(self.env.now)
                if machine.safety_lockout:
                    machine.current_job = None
                    continue

                machine.total_runtime_hr += step_hr
                machine.units_processed += batch_units
                units_remaining -= batch_units
                if order.current_stage_idx == len(order.active_route()) - 1:
                    order.completed_qty = total_units - units_remaining
                machine.current_job_progress_pct = ((total_units - units_remaining) / total_units) * 100.0

                failure_mode = machine.step_degradation(
                    quality_tier=order.quality_tier,
                    duration_hr=step_hr,
                    rng=self.machine_rng,
                    nominal_air_temp=nominals["air_temp"],
                    nominal_process_temp=nominals["process_temp"],
                    nominal_rpm=nominals["rpm"],
                    nominal_torque=nominals["torque"],
                )

                if failure_mode is not None:
                    # Breakdown occurred!
                    machine.breakdown_count += 1
                    self.active_breakdowns.add(machine_id)
                    self.pending_pm_machines.discard(machine_id)
                    machine.current_job = None
                    # Severe overstrain or power fault can trigger Safety Lockout
                    if failure_mode in ("OSF", "PWF") and (
                        machine.operating_condition.tool_wear_min * machine.operating_condition.torque_nm > 13200.0
                        or machine.operating_condition.power_watts > 9300.0
                    ):
                        machine.safety_lockout = True
                        machine.safety_lockout_reason = f"AI4I {failure_mode} safety threshold breached"
                        machine.status = "Safety Lockout"
                        self.log_event(
                            "safety_lockout",
                            f"Machine {machine_id} entered Safety Lockout due to {failure_mode}.",
                            severity="critical",
                            machine_id=machine_id,
                            order_id=order.order_id,
                            payload={"failure_mode": failure_mode},
                        )
                    else:
                        machine.status = "Breakdown"
                        self.log_event(
                            "machine_breakdown",
                            f"Machine {machine_id} breakdown ({failure_mode}) during {order.order_id}.",
                            severity="critical",
                            machine_id=machine_id,
                            order_id=order.order_id,
                            payload={"failure_mode": failure_mode, "tool_wear": round(machine.operating_condition.tool_wear_min, 1)},
                        )
                    # Trigger corrective repair (releases resource when exiting `with`)
                    self.env.process(self._run_maintenance(machine_id, "corrective", f"Breakdown repair ({failure_mode})", failure_mode=failure_mode))

            # A mid-job service decision takes effect only between safe batches.
            if machine_id in self.pending_pm_machines and machine.can_process_job()[0]:
                self.pending_pm_machines.remove(machine_id)
                yield from self._run_maintenance(machine_id, "preventive", "Batch boundary PM")
            # Pause outside `with` so maintenance can acquire machine_resource
            if machine.status in ("Breakdown", "Safety Lockout", "Under Maintenance"):
                yield self.env.timeout(0.25)

        machine.current_job = None
        machine.current_job_progress_pct = 0.0
        if machine.status == "Running":
            machine.status = "Idle"

    def _run_maintenance(
        self,
        machine_id: str,
        maint_type: str,
        reason: str,
        failure_mode: Optional[str] = None,
    ):
        if machine_id in self.active_maintenance_machines:
            return
        self.active_maintenance_machines.add(machine_id)
        machine = self.factory.machines[machine_id]
        breakdown_entered_hr = float(self.env.now) if machine.status in ("Breakdown", "Safety Lockout") else None

        block = self._start_block(machine_id, "breakdown", failure_mode=failure_mode) if breakdown_entered_hr is not None else None
        try:
            with self.machine_resources[machine_id].request() as m_req, self.maintenance_crew.request() as tech_req:
                yield m_req & tech_req
                start_hr = breakdown_entered_hr if breakdown_entered_hr is not None else float(self.env.now)
                if block is None:
                    block = self._start_block(machine_id, "pm" if maint_type == "preventive" else "breakdown")
                machine.status = "Under Maintenance"
                machine.current_job = None

                shift = self.factory.current_shift(float(self.env.now))
                dur = (
                    machine.preventive_maintenance_duration_hr
                    if maint_type == "preventive"
                    else machine.corrective_maintenance_duration_hr
                )
                # Slightly slower repair on night shift (fewer techs)
                if shift["maintenance_techs_available"] <= 1:
                    dur *= 1.15

                yield self.env.timeout(dur)

                end_hr = float(self.env.now)
                block["end"] = end_hr
                self.active_breakdowns.discard(machine_id)
                actual_dur = end_hr - start_hr
                machine.total_downtime_hr += actual_dur

                direct_cost = (machine.pm_cost if maint_type == "preventive" else machine.cm_cost) * shift["hourly_rate_multiplier"]
                downtime_cost = actual_dur * machine.downtime_cost_per_hr
                self.total_maintenance_cost += direct_cost
                self.total_downtime_cost += downtime_cost

                machine.apply_maintenance(maint_type, end_hr, self.machine_rng, notes=reason)

                rec = {
                    "machine_id": machine_id,
                    "maintenance_type": maint_type,
                    "failure_mode": failure_mode,
                    "start_time_hr": round(start_hr, 2),
                    "end_time_hr": round(end_hr, 2),
                    "cost": round(direct_cost, 2),
                    "downtime_cost": round(downtime_cost, 2),
                    "technician_shift": shift["shift_id"],
                    "notes": reason,
                }
                machine.maintenance_history.append(rec)
                machine.downtime_history.append(
                    {
                        "start_hr": round(start_hr, 2),
                        "end_hr": round(end_hr, 2),
                        "duration_hr": round(actual_dur, 2),
                        "reason": f"{maint_type} ({failure_mode or 'PM'})",
                    }
                )
                self.maintenance_records.append(rec)
                self.log_event(
                    "maintenance_completed",
                    f"{maint_type.title()} maintenance completed on {machine_id} (duration {actual_dur:.2f}h, health={machine.health_score:.1f}%).",
                    severity="info",
                    machine_id=machine_id,
                    payload=rec,
                )
        finally:
            self.active_maintenance_machines.discard(machine_id)

    def _inspect_and_finalize_order(self, order: OrderState):
        route = order.active_route()
        worst_machine = min((self.factory.machines[mid] for mid in route), key=lambda m: m.health_score)
        defect_prob = worst_machine.defect_probability(order.quality_tier)

        with self.qa_inspectors.request() as qa_req:
            yield qa_req
            insp_dur = 0.35 if order.extra_inspection_requested else 0.18
            yield self.env.timeout(insp_dur)

            shift = self.factory.current_shift(float(self.env.now))
            insp_cost = (95.0 if order.extra_inspection_requested else 45.0) * shift["hourly_rate_multiplier"]
            self.total_inspection_cost += insp_cost

            defects = int(self.quality_rng.binomial(order.quantity, defect_prob))
            # AI extra inspection catches marginal defects early and reduces scrap via targeted rework
            order.defective_qty = defects
            order.good_qty = max(0, order.quantity - defects)
            self.completed_units_total += order.good_qty
            self.defective_units_total += defects

            if defects > 0:
                self.total_scrap_rework_cost += defects * order.scrap_cost_per_unit

            defect_rate = defects / max(1, order.quantity)
            hold_limit = self.factory.defect_hold_threshold_pct / 100.0
            # Hold lot if defect rate exceeds configured QA threshold OR Quality Agent explicitly requested hold
            if defect_rate > hold_limit or order.lot_status == "Held":
                order.lot_status = "Held"
                order.status = "Quality Hold"
                lot_status = "Held"
                self.log_event(
                    "quality_hold",
                    f"Order {order.order_id} held by QA ({defects}/{order.quantity} defects, rate={defect_rate*100:.1f}%).",
                    severity="warning",
                    machine_id=worst_machine.machine_id,
                    order_id=order.order_id,
                )
            elif defects:
                # Below the hold threshold, replace short units before allowing full dispatch.
                self._rework_and_release_lot(order)
                lot_status = "Released"
            else:
                order.lot_status = "Passed"
                order.status = "Ready to Dispatch"
                lot_status = "Passed"

            self.quality_inspections.append(
                {
                    "order_id": order.order_id,
                    "machine_id": worst_machine.machine_id,
                    "timestamp_hr": round(float(self.env.now), 2),
                    "inspected_qty": order.quantity,
                    "defective_qty": defects,
                    "lot_status": lot_status,
                    "inspector_shift": shift["shift_id"],
                    "notes": f"Defect prob={defect_prob:.3f}",
                }
            )
            order.completed_at_hr = float(self.env.now)

        # In rule-based mode, held lots automatically enter a slow blanket rework/reinspection queue
        if self.mode == "rule_based":
            if order.lot_status == "Held":
                yield self.env.timeout(1.4)
                self._rework_and_release_lot(order)
            if order.lot_status in ("Passed", "Released"):
                self._dispatch_order_internal(order)

    def _rework_and_release_lot(self, order: OrderState) -> None:
        rework_units = order.defective_qty
        if rework_units > 0:
            self.total_scrap_rework_cost += rework_units * order.rework_cost_per_unit
            # Rework recovers defective units to meet full order quantity
            recovered = rework_units
            order.good_qty = min(order.quantity, order.good_qty + recovered)
            self.completed_units_total += recovered
        order.lot_status = "Released"
        order.status = "Ready to Dispatch"
        self.log_event(
            "lot_released",
            f"Quality lot for {order.order_id} reworked & released ({order.good_qty}/{order.quantity} good units).",
            order_id=order.order_id,
        )

    def _dispatch_order_internal(self, order: OrderState) -> tuple[bool, str]:
        # Hard operational constraint: Quality-held lots can NEVER be dispatched
        if order.lot_status == "Held" or order.status == "Quality Hold":
            return False, f"Hard constraint: Order {order.order_id} is on Quality Hold and cannot be dispatched"
        if order.status != "Ready to Dispatch":
            return False, f"Order {order.order_id} is not ready for dispatch (status={order.status})"
        if order.good_qty < order.quantity:
            # Must rework before full dispatch; cannot silently mark defective units as accepted
            return False, f"Hard constraint: Order {order.order_id} has {order.good_qty}/{order.quantity} good units; defective items cannot be silently accepted"

        order.status = "Dispatched"
        order.dispatched_at_hr = float(self.env.now)
        self.log_event(
            "order_dispatched",
            f"Order {order.order_id} dispatched at {order.dispatched_at_hr:.2f}h (due {order.due_time_hr:.1f}h).",
            order_id=order.order_id,
        )
        return True, f"Order {order.order_id} dispatched"

    def _replenish_delivery_process(self, po):
        # Re-read ETA on wake-up so repeated live supplier delays affect actual delivery.
        sup = self.factory.inventory.suppliers[po.supplier_id]
        if float(self.supply_rng.random()) > sup["reliability"]:
            po.expected_arrival_hr += float(self.supply_rng.uniform(0.5, 2.0))
        while po.expected_arrival_hr > self.env.now:
            yield self.env.timeout(po.expected_arrival_hr - self.env.now)
        self.factory.inventory.materials[po.material_id].receive_delivery(po.quantity)
        po.delivered = True
        self.log_event(
            "material_delivered",
            f"{po.po_id}: Received {po.quantity} of {po.material_id} at {self.env.now:.2f}h.",
            material_id=po.material_id,
        )

    def validate_and_execute_action(
        self, agent_name: str, action: str, params: Dict[str, Any]
    ) -> tuple[bool, str]:
        """
        Single validated gateway for all agent & baseline actions.
        Enforces role permissions and all hard operational constraints.
        """
        result = self._apply_action(agent_name, action, params)
        self.audit_constraints()
        return result

    def _apply_action(self, agent_name: str, action: str, params: Dict[str, Any]) -> tuple[bool, str]:
        allowed = AGENT_TOOL_PERMISSIONS.get(agent_name, set())
        if action not in allowed:
            msg = f"Permission denied: {agent_name} is not permitted to invoke '{action}'"
            self.rejected_actions.append({"time": float(self.env.now), "agent": agent_name, "action": action, "reason": msg})
            return False, msg

        if action in ("schedule_maintenance", "request_emergency_maintenance"):
            mid = params.get("machine_id")
            machine = self.factory.machines.get(mid)
            if not machine:
                return False, f"Unknown machine_id '{mid}'"
            if machine.status == "Under Maintenance" or mid in self.active_maintenance_machines:
                return False, f"Machine {mid} is already under maintenance"
            if action == "request_emergency_maintenance" or machine.status in ("Breakdown", "Safety Lockout"):
                self.env.process(self._run_maintenance(mid, "corrective" if machine.status == "Breakdown" else "preventive", params.get("reason", "Emergency maintenance")))
                return True, f"Emergency maintenance started on {mid}"
            machine.scheduled_pm_requested = True
            machine.scheduled_pm_window_hr = float(self.env.now)
            self.pending_pm_machines.add(mid)
            return True, f"Preventive maintenance queued for {mid} at next safe batch boundary"

        if action == "trigger_safety_lockout":
            mid = params.get("machine_id")
            machine = self.factory.machines.get(mid)
            if not machine:
                return False, f"Unknown machine_id '{mid}'"
            machine.safety_lockout = True
            machine.current_job = None
            machine.safety_lockout_reason = params.get("reason", "Agent safety lockout")
            machine.status = "Safety Lockout"
            self.log_event("safety_lockout", f"Safety Lockout triggered on {mid}: {machine.safety_lockout_reason}", severity="critical", machine_id=mid)
            return True, f"Safety lockout active on {mid}"

        if action == "override_safety_lockout":
            # Explicitly forbidden hard constraint
            return False, "Hard constraint: Safety lockout cannot be overridden by any agent"

        if action == "hold_production_lot":
            oid = params.get("order_id")
            order = self.factory.orders.get(oid)
            if not order:
                return False, f"Unknown order_id '{oid}'"
            if order.status == "Dispatched":
                return False, f"Order {oid} is already dispatched"
            order.lot_status = "Held"
            if order.status == "Ready to Dispatch":
                order.status = "Quality Hold"
            self.log_event("quality_hold", f"Quality Agent placed hold on {oid}: {params.get('reason', 'defect risk')}", severity="warning", order_id=oid)
            return True, f"Order {oid} placed on Quality Hold"

        if action == "request_quality_inspection":
            oid = params.get("order_id")
            order = self.factory.orders.get(oid)
            if not order:
                return False, f"Unknown order_id '{oid}'"
            order.extra_inspection_requested = True
            return True, f"Additional quality inspection flagged for {oid}"

        if action == "release_production_lot":
            oid = params.get("order_id")
            order = self.factory.orders.get(oid)
            if not order:
                return False, f"Unknown order_id '{oid}'"
            if order.lot_status != "Held":
                return False, f"Order {oid} is not currently on Quality Hold"
            if order.status != "Quality Hold" or not params.get("rework_completed", False):
                return False, "Hard constraint: Cannot release held lot without completed rework & inspection"
            self._rework_and_release_lot(order)
            return True, f"Order {oid} reworked and released for dispatch"

        if action == "prioritize_order":
            oid = params.get("order_id")
            order = self.factory.orders.get(oid)
            if not order:
                return False, f"Unknown order_id '{oid}'"
            if order.status == "Dispatched":
                return False, f"Order {oid} already dispatched"
            order.priority_boost = max(order.priority_boost, int(params.get("boost", 2)))
            return True, f"Priority boosted for {oid} (effective rank={order.priority_rank})"

        if action == "reschedule_order":
            oid = params.get("order_id")
            target_line = params.get("target_line")
            order = self.factory.orders.get(oid)
            if not order:
                return False, f"Unknown order_id '{oid}'"
            if order.status not in ("Pending", "Queued"):
                return False, f"Cannot reroute {oid} while status is {order.status}"
            if target_line not in order.line_machine_routes:
                return False, f"Order {oid} ({order.product_id}) has no valid routing on {target_line}"
            order.assigned_line = target_line
            order.reschedule_count += 1
            self.log_event("order_rescheduled", f"Order {oid} rerouted to {target_line}.", order_id=oid)
            return True, f"Order {oid} rerouted to {target_line}"

        if action == "reserve_material":
            oid = params.get("order_id")
            order = self.factory.orders.get(oid)
            if not order:
                return False, f"Unknown order_id '{oid}'"
            ok, msg = self.factory.inventory.reserve_for_order(oid, order.bom, order.quantity)
            if ok:
                order.materials_reserved = True
            return ok, msg

        if action == "request_replenishment":
            mat_id = params.get("material_id")
            qty = params.get("quantity")
            expedited = bool(params.get("expedited", False))
            ok, msg, po = self.factory.inventory.create_purchase_order(mat_id, qty, float(self.env.now), expedited=expedited)
            if ok and po:
                self.env.process(self._replenish_delivery_process(po))
                self.log_event("replenishment_ordered", msg, material_id=mat_id, payload={"po_id": po.po_id, "expedited": expedited})
            return ok, msg

        if action == "dispatch_order":
            oid = params.get("order_id")
            order = self.factory.orders.get(oid)
            if not order:
                return False, f"Unknown order_id '{oid}'"
            return self._dispatch_order_internal(order)

        return False, f"Unknown action '{action}'"

    def step(self, hours: float = 1.0) -> None:
        target = min(self.horizon_hours, float(self.env.now) + hours)
        while float(self.env.now) < target - 1e-9:
            next_stop = min(target, math.floor(float(self.env.now) + 1.0 + 1e-9))
            if self.controller_callback and abs(float(self.env.now) - self.last_tick_processed_hr) > 1e-6:
                self.last_tick_processed_hr = float(self.env.now)
                self.controller_callback(self)
            self.env.run(until=next_stop)
            self.audit_constraints()
            if self.controller_callback and abs(float(self.env.now) - self.last_tick_processed_hr) > 1e-6:
                self.last_tick_processed_hr = float(self.env.now)
                self.controller_callback(self)

    def run_all(self) -> None:
        self.step(self.horizon_hours - float(self.env.now))
