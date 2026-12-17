# MX1 System Architecture

> **Current evidence** · Use the [five-minute script](manager-demo.md) and [held-out results](results_note.md) for the final presentation. Any earlier 48-hour examples and seeds 1–50 below are practice material.


## AI4I maintenance check

[Training and demonstration guide](AI4I-Manager-Guide.md) · Training runs offline with scikit-learn. FastAPI reads a small, versioned JSON decision tree and uses the same feature calculations for draft readings, client pre-flight and machine snapshots. The authenticated `GET /api/maintenance/ai4i` returns test statistics, examples and ranges. The read-only `POST /api/maintenance/ai4i/check` accepts exactly five sensor fields. It cannot change simulated state. The classifier recommends inspection when a matching training branch has a majority of failures. Outside the training ranges it abstains. The original simulator formula and validated agent actions remain independent.

## Optional local Qwen3 4B provider

The [Ollama adapter](../backend/app/services/ollama.py) checks the exact local model on the loopback interface and uses a role-specific JSON schema. A specialist can propose or defer an eligible action. The Coordinator receives the choices, simulator-priced alternatives and specialist votes. It selects the final action and purpose. Only the server can supply simulator tool arguments. Each action still passes through the execution gateway. Live Qwen runs are labeled ollama_local and carry the ollama_qwen3_4b source in replay. Original policy results stay separate.

Authenticated endpoints include GET /api/simulation/ollama (installed model status) and GET /api/simulation/ollama/example (recorded example metadata). Both example arms use the normal authenticated replay route. [Startup, controls and failure handling](ollama.md)

## 1. Layered Design

1. **Discrete-Event Digital Twin (`backend/app/simulator/`)**
   - `SimulationEngine` runs on `simpy.Environment` with isolated `PCG64` RNG streams (`machine_rng`, `quality_rng`, `supply_rng`) for strict reproducibility.
   - `MachineState` implements AI4I 2020 physical degradation:
     - Tool wear increments by product tier (`L: +2`, `M: +3`, `H: +5` min per cycle equivalent).
     - Five failure checks every processing step: **TWF** (200–240 min), **OSF** (`wear * torque > 11k/12k/13k`), **HDF** (`temp_delta < 8.6 K` & `rpm < 1380`), **PWF** (`power < 3500 W` or `> 9000 W`), **RNF** (0.1%).
   - `InventoryManager` tracks `on_hand`, `reserved`, `available`, open POs, and time-integrated holding costs.

2. **Hard Constraint & Permission Gateway (`validate_and_execute_action`)**
   - Enforces `AGENT_TOOL_PERMISSIONS` in Python code:
     - Maintenance Agent: `schedule_maintenance`, `request_emergency_maintenance`, `trigger_safety_lockout`
     - Quality Agent: `hold_production_lot`, `request_quality_inspection`, `release_production_lot`
     - Scheduling Agent: `prioritize_order`, `reschedule_order`, `dispatch_order`
     - Materials Agent: `reserve_material`, `request_replenishment`
   - Enforces physical invariants independently of AI output:
     - `Safety Lockout` cannot be overridden and blocks all job execution.
     - `Quality Hold` blocks `dispatch_order` until rework & inspection release the lot.
     - Negative inventory (`on_hand < 0` or `available < 0`) is rejected.
     - Machines in `Under Maintenance` or `Breakdown` cannot accept jobs.

3. **Multi-Agent Reasoning & Coordinator (`backend/app/agents/`)**
   - `ClaudeAdapter` integrates official `anthropic` Messages API + tool calling (`submit_agent_proposals`, `commit_coordinator_decisions`) when `ANTHROPIC_API_KEY` is provided.
   - When operating without API credits (`ai_multi_agent`), the local multi-objective policy engine executes the exact same 4 specialist evaluations and Coordinator conflict resolver (`local_policy_fallback`).

4. **Evaluation Engine (`backend/app/evaluation/`)**
   - `baseline.py`: Rule-based factory (10h fixed runtime PM intervals, FIFO dispatch, static reorder threshold, standard QA rework).
   - `comparison.py`: Practice runs across 50 seeds (`1..50`) and a frozen test (`73001..73050`) with Student-t 95% confidence intervals and paired p-values.

5. **Database & API (`backend/app/models/`, `backend/app/api/`)**
   - 18 SQLAlchemy tables storing factory configuration, runs, KPIs, proposals, coordinator decisions, events, maintenance records, and QA inspections for full run replay.

## Interactive simulation

The React application owns the timer in `services/watch.ts`. The interval asks for one hour every second, skips outstanding requests and carries the active run ID. App-level state lets the clock continue across pages. Mounted data views refresh on status changes. Idle tabs check status every five seconds. Each factory has its own SimulationManager, which serializes run mutations and stores SQLite snapshots. Use one server worker.

The built-in client, operator and admin share the original demo database. Registered clients use separate SQLite files and benchmark folders under `<database>.clients/`. The server selects the workspace from the authenticated account. A new factory starts at hour zero with machine and product definitions, zero material stock and no orders, quality observations or previous runs. The simulator opens a preview at hour zero on server restart. Saved inputs and recorded history persist. Inputs saved before account separation remain in the shared demo because they have no recorded owner.

| Endpoint | Purpose |
|---|---|
| POST /api/simulation/disrupt | Authenticated JSON with run_id, kind and optional po_id. Kinds are m2_spike, rush_order and po_delay. The last requires an undelivered PO. |
| POST /api/simulation/step | Accepts hours and an optional run_id guard. |
| GET /api/simulation/status | Includes active breakdown IDs, held lot IDs, eligible M2 job, open POs, recent shocks and measured KPIs. |
| GET /api/factory/orders | Returns line membership, clock, horizon, orders, reroutes and active-run machine intervals. |
| GET /api/agents | Returns the recent feed and all active-run conflict decisions with estimated costs. |
| GET /api/simulation/{run_id}/replay | Returns stored events, decisions, outcomes and available cost comparisons. Machine timeline intervals are active-run data. |
| POST /api/client/import/{kind}?extension=csv or xlsx | Sends raw file bytes as application/octet-stream. The response is a validated preview. Saving still uses PUT /api/client/config. |

The M2 shock changes wear, temperature gap, risk and health during an active job. Local policies reevaluate at the same clock time. The rush action creates a queued order using the first configured product's routing and BOM. The supplier process checks the new ETA when its previous timer fires. No shock edits saved configuration. Identical proposals at the same timestamp are evaluated once.

A machine records contiguous work between micro-batches, a separate maintenance interval or a breakdown interval. An unfinished interval has a null end and draws only up to the current clock. Corrective repair includes waiting after failure. The header tracks a failure through repair, even when the machine displays Under Maintenance. Preventive service has its own color.

### Cost comparisons and monitoring

The local Coordinator stores both itemized estimates, rounded to cents, the winner and the policy reason with the proposal snapshot. No database migration is needed. Earlier records without estimates keep their original explanations. Live Claude receives an optional structured cost schema. Missing estimates are labeled unavailable.

- Service estimate = shift-adjusted PM + shift-adjusted service hours × hourly downtime cost + incremental late exposure for the active job. The estimate uses remaining route time and current stage progress. It ignores future random failures and technician waiting.
- Deferral estimate = failure probability × shift-adjusted repair cost + failure probability × adjusted repair hours × downtime rate. The 30% risk or 165-minute wear threshold can override price. Otherwise lower estimated cost wins, with ties favoring service.
- For an unconfirmed urgent quality hold, compare inspection plus exposure from a minimum 0.4h wait with inspection alone. Keep inspection. For a high-buffer expedited PO, compare immediate stock purchase and surcharge with deferring that purchase. Zero immediate spend does not mean a future free delivery.
- Shield audits after agent actions, at step boundaries and at KPI reads count distinct stock, missing-material, unavailable-machine and invalid-dispatch breaches by subject. Permission failures and blocked actions are separately rejected by the action gateway.

### File templates, results and browser state

Use the [example files](examples). Accepted formats are comma-separated UTF-8 CSV and the first worksheet of XLSX, up to 2 MiB, 500 data rows and a 12 MiB expanded workbook. Use plain values and unique headers. Inventory files update matching draft materials, preserving omitted rows and optional columns. Order files replace the draft order list. One invalid row rejects the preview.

- Orders require order_id, product_id, quantity, priority, assigned_line, arrival_time_hr, due_time_hr and customer. Use a unique ID up to 32 characters, a configured product, positive whole quantity, Urgent/High/Normal/Low priority, LINE-A or LINE-B and a deadline later than arrival.
- Inventory requires material_id and initial_stock. Optional fields are reorder_level, reorder_quantity, unit_cost and holding_cost_per_unit_hr. Quantities and prices must be nonnegative. Reorder quantity must be positive.
- Run comparison stores the latest, previous and optional pinned summaries by user ID in sessionStorage. Closing the tab ends the session. The report is generated locally as printable HTML with escaped client text. It calculates savings as baseline cost minus agent cost.
- Vite lazy-loads each page and separates React, Lucide and Recharts. The size threshold is unchanged.

## Monthly evaluation and durable replay

The evaluation endpoint accepts 720 hours in addition to its previous 12–168 hour range. Interactive runs retain their existing limits. The 720-hour order generator and rolling forecast are restricted to the benchmark. The simulator audits after action calls, at step boundaries and on KPI reads.

The [archive service](../backend/app/evaluation/archive.py) writes one compressed ZIP per experiment, with a unique evaluation identifier and one replay file for each seed and controller. Publication is atomic. The server reads one episode on demand. GET /api/simulation/benchmarks lists completed archives, GET /api/simulation/results accepts an optional evaluation_id, and GET /api/simulation/{run_id}/replay supports saved benchmark IDs. When no archive exists the comparison screen labels the bundled 48-hour reference. CLI and demo use output/benchmarks. See [storage and validation](monthly.md).
