# MX1 – Multi-Agent Factory Control Tower on a Digital Twin

> **Monthly verification** · See the [30-day benchmark, all 100 saved runs and replay instructions](monthly.md). The original 48-hour quick demonstration retains its own results. Select the matching duration before presenting figures.
## Complete Project Explanation & Internship Presentation Guide

---

## 1. Executive Summary (Elevator Pitch)

**MX1** is an end-to-end **AI-Powered Manufacturing Control Tower** built on top of a **Discrete-Event Digital Twin**. In real factories, Maintenance, Quality, Production Scheduling, and Materials departments often issue conflicting decisions—for example, Maintenance wants to halt a degrading machine right when Scheduling needs it for an urgent customer order.

MX1 solves this by pairing a physics-grounded **SimPy Digital Twin** (modeling 2 production lines, 5 machines, raw materials, BOMs, shifts, and AI4I 2020 failure physics) with **4 specialised AI agents and a central Coordinator Agent**. Every decision is negotiated, validated against strict hard safety/quality/inventory constraints, logged for full replay, and statistically benchmarked against a traditional rule-based factory across **50 paired seeded simulation experiments**.

**Measured results from 50 paired seeds**

- On-time, in-full delivery rose from 46.58% to 61.17%. The average paired gain was 14.58 percentage points.
- Average cost fell from $55,714.29 to $44,415.55. The mean paired saving was $11,298.75.
- Average defect rate fell from 8.49% to 5.50%. Good output rose from 402.5 to 476.4 units.
- Downtime increased from 23.60 to 25.96 machine-hours. No modeled constraint breach was recorded in the 100 simulations.

See the [measured results](results_note.md), [plain-English glossary](START_HERE.md), [presentation script](demo_script.md) and [test record](testing.md).

---

## 2. Problem Statement & Motivation

In traditional manufacturing operations:
1. **Siloed Optimization Causes Conflicts:**
   - *Maintenance* optimizes machine uptime and prevents catastrophic breakdowns.
   - *Quality* optimizes zero-defect containment and blocks risky production batches.
   - *Production Scheduling* optimizes delivery deadlines (OTIF) and line throughput.
   - *Materials* optimizes stock availability and procurement/holding costs.
2. **Rule-Based Heuristics Are Rigid:**
   - Fixed-interval preventive maintenance stops healthy machines unnecessarily or misses sudden wear spikes.
   - FIFO dispatching ignores slack time and bottlenecks.
   - Static reorder points over-order late in a schedule or miss urgent shortages.
3. **Why a Digital Twin + Multi-Agent Control Tower?**
   - Rather than testing risky policies on physical machines, agents observe a realistic virtual plant, negotiate trade-offs quantitatively, and execute only actions approved by a hard-constraint validator.

---

## 3. System Architecture (End-to-End)

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    React + TypeScript Control Tower UI                  │
│  Login & Signup │ Client Data & AI Journey │ Overview │ Digital Twin    │
│  Agent Room │ Prod │ Inv │ QA/Maint │ Sim Lab │ Comparison │ Replay     │
└───────────────────────────────────┬─────────────────────────────────────┘
                                    │ REST + JWT Bearer Auth
┌───────────────────────────────────▼─────────────────────────────────────┐
│                        FastAPI Backend (/api/*)                         │
│  SimulationManager  │  SQLAlchemy ORM (SQLite)  │  PBKDF2 + HMAC-JWT    │
└───────────┬───────────────────────────────────────────┬─────────────────┘
            │                                           │
┌───────────▼───────────────────────────┐   ┌───────────▼─────────────────┐
│    Multi-Agent Reasoning Plane        │   │  Rule-Based Baseline Mode   │
│  • Maintenance Agent                  │   │  • Fixed 10h PM Intervals   │
│  • Quality Agent                      │   │  • FIFO Order Dispatch      │
│  • Scheduling Agent                   │   │  • Static Reorder Threshold │
│  • Materials Agent                    │   │  • Reactive QA Rework       │
│  • Coordinator Agent (Conflict Res.)  │   └───────────┬─────────────────┘
│  • ClaudeAdapter (Anthropic / Policy) │               │
└───────────┬───────────────────────────┘               │
            │ Validated Tool Calls                      │
┌───────────▼───────────────────────────────────────────▼─────────────────┐
│              Hard Constraint & Tool Permission Validator                │
│  Safety Lockout │ Non-Negative Stock │ QA Hold Gate │ Role Permissions  │
└───────────────────────────────────┬─────────────────────────────────────┘
                                    │
┌───────────────────────────────────▼─────────────────────────────────────┐
│               SimPy Discrete-Event Digital Twin Engine                  │
│  Line A (M1 -> M2 -> M3)  │  Line B (M4 -> M5)  │  AI4I 2020 Physics    │
│  24 Orders │ 4 Products & BOMs │ 6 Materials │ 3 Shifts │ 13 Employees  │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 4. Deep Dive: Digital Twin & AI4I 2020 Physics

### Plant Layout
- **Line A (Heavy Machining & Assembly):**
  - `M1` – Raw Material Processing
  - `M2` – Assembly (starts partially worn at 118 min tool wear to trigger realistic early maintenance/scheduling conflicts)
  - `M3` – Packaging
- **Line B (Component Processing & Final QA):**
  - `M4` – Component Processing
  - `M5` – Final Inspection
- Machine names, capacities, and cycle times are editable from both the API and the Digital Twin UI.

### Machine Failure Modeling (AI4I 2020 Dataset, CC BY 4.0)
Instead of arbitrary random breakdowns, `MachineState.step_degradation()` models the 5 mathematical failure modes from Stephan Matzka's **AI4I 2020 Predictive Maintenance Dataset**:
1. **TWF (Tool Wear Failure):** Tool wear accumulates (+2/+3/+5 min per cycle equivalent for L/M/H quality tiers) and fails in `[200, 240]` min.
2. **OSF (Overstrain Failure):** `tool_wear * torque` exceeds `11,000` (L), `12,000` (M), or `13,000` (H) min·Nm.
3. **HDF (Heat Dissipation Failure):** `(process_temp - air_temp) < 8.6 K` while `rotational_speed < 1380 rpm`.
4. **PWF (Power Failure):** `torque * omega` falls outside `[3500 W, 9000 W]`.
5. **RNF (Random Failure):** `0.1%` independent baseline process failure chance.

When `health_score < 55%` or `tool_wear > 155 min`, the machine enters `Degraded` status (28% slower cycle time and elevated defect probability). Extreme OSF/PWF faults trigger `Safety Lockout`.

---

## 5. Deep Dive: Multi-Agent System & Conflict Resolution

### Role-Scoped Specialist Agents
Each agent only accesses tools permitted for its domain (enforced in `backend/app/simulator/simulation_engine.py` via `AGENT_TOOL_PERMISSIONS`):

| Agent | Monitored Data | Permitted Simulator Actions |
| :--- | :--- | :--- |
| **Maintenance Agent** | Machine health, AI4I wear, `wear*torque`, thermal delta, failure prob, technician shift count | `schedule_maintenance`, `request_emergency_maintenance`, `trigger_safety_lockout` |
| **Quality Agent** | Defect rates, inspection logs, degraded machines, held/ready lots | `hold_production_lot`, `request_quality_inspection`, `release_production_lot` |
| **Scheduling Agent** | Order queue, due dates, slack time, line congestion, machine availability | `prioritize_order`, `reschedule_order`, `dispatch_order` |
| **Materials Agent** | On-hand/reserved stock, open POs, supplier lead times, schedule BOM demand | `reserve_material`, `request_replenishment` |
| **Coordinator Agent** | All 4 proposals + plant summary | Evaluates conflicts, approves/rejects, commits validated actions |

### Verified mid-job example

1. On the 24-order plant at seed 42, Reset Interactive advances to 1h. M2 is processing ORD-1001. Trigger the M2 thermal and wear spike.
2. Maintenance proposes service. Quality requests additional inspection. The Coordinator observes 178 min of wear and 37.93% modeled failure risk.
3. Planned service costs $475.00 plus $879.75 downtime and no incremental late fee. Deferral has $853.42 expected repair cost and $934.33 expected downtime. The service estimate is $433 lower.
4. The local policy selects service at the next five-unit batch boundary if risk is at least 30%, wear is at least 165 minutes or the service estimate is no greater than the deferral estimate. It can defer a lower-risk proposal. The separate quality decision keeps inspection mandatory.
5. Open the [demo script](demo_script.md) for the screen sequence, card, timing and manager explanation.

### Claude Integration & Honest Fallback Architecture
- `ClaudeAdapter` (`backend/app/agents/claude_adapter.py`) uses the official `anthropic` SDK with structured tool calling (`submit_agent_proposals`, `commit_coordinator_decisions`) and reads `ANTHROPIC_API_KEY` strictly from environment variables.
- Because zero-cost Claude API credits were not available in this environment, live Claude mode reports its blocker honestly, and the project runs a clearly labeled `local_policy_fallback` mode so every feature, experiment, and replay can be demonstrated at **₹0 cost**.

---

## 6. Hard Operational Constraints and Observed Violations

All actions—from AI agents or baseline rules—pass through `SimulationEngine.validate_and_execute_action()`:
1. **Safety Lockout:** A locked-out machine cannot process jobs; `override_safety_lockout` is unconditionally rejected.
2. **Material Availability:** Orders cannot start without BOM material reserved; inventory can never go negative.
3. **Quality Hold Gate:** `dispatch_order` rejects any lot in `Held` status or with `good_qty < quantity`; held lots must undergo rework & release first.
4. **Machine Availability:** Machines in `Breakdown` or `Under Maintenance` cannot accept jobs.
5. **Permission Enforcement:** Agents attempting unauthorized tools are blocked and logged.

---

## 7. Key Engineering Challenges & How They Were Solved

1. **Challenge 1 – Accurate SimPy Downtime Accounting:**
   - *Discovery:* Early 50-seed runs showed abnormally high AI downtime because `_run_maintenance` captured `start_hr` *before* acquiring the SimPy machine resource, counting active job execution time as maintenance downtime.
   - *Fix:* Updated `_run_maintenance` to record downtime start upon entering maintenance (or breakdown onset), yielding accurate utilization and downtime costs.
2. **Challenge 2 – End-of-Horizon Inventory Over-Ordering:**
   - *Discovery:* Ordering fixed `reorder_quantity` batches near hour 40 left thousands of dollars of unused stock by hour 48.
   - *Fix:* Upgraded the Materials Agent to compute total remaining unreserved BOM demand across the schedule (MRP logic) and right-size orders, reducing material procurement spend by **36.1%** vs the static baseline.
3. **Challenge 3 – Windows Smart App Control & Rollup Native Addon:**
   - *Discovery:* Windows Application Control blocked Rollup's unsigned `.node` binary during `vite build`.
   - *Fix:* Configured `@rollup/wasm-node` WebAssembly drop-in so TypeScript compilation and Vite bundling run cleanly with zero native `.node` blockers.
4. **Challenge 4 – SPA Catch-All Routing Returning `405 Method Not Allowed` on Signup:**
   - *Discovery:* FastAPI's `@app.get("/{full_path:path}")` SPA fallback caught unmatched `POST /api/*` routes as `405 Method Not Allowed` when an older server lacked `/api/auth/register` or during Vite `preview`.
   - *Fix:* Guarded `serve_spa` in `backend/app/main.py` so `api` / `api/*` paths always return `404` instead of `405`, added `/api` proxy rules to `preview` in `frontend/vite.config.ts`, and added a clear 405 diagnostic message in `frontend/src/services/api.ts`.

---

## 8. Client Onboarding & Live Guided Journey

Beyond static preloaded dashboards, MX1 implements an interactive **Client Data & AI Journey** (`ClientWorkspacePage.tsx`, `backend/app/services/client_service.py`):
1. **Client Sign In / Self-Registration:** Clients can log in (`client@mx1-factory.local` / `MX1Client!2026`) or create a new client account (`POST /api/auth/register`) and land directly on the onboarding wizard.
2. **Custom Factory Data Entry (`GET`/`PUT /api/client/config`):** Clients enter or edit their actual production orders, delivery deadlines, priorities, machine health/wear/torque/RPM, raw material stock levels, product BOMs, QA lot hold thresholds, and pre-run inspection alerts—persisted in SQLite.
3. **AI Pre-Flight Analysis (`POST /api/client/analyse`):** Before running the simulation, all 4 specialist agents and the Coordinator inspect the client's exact inputs to flag machine `CRITICAL`/`ELEVATED` breakdown risks, BOM material deficits, tight-slack orders, and cross-department conflicts.
4. **Side-by-Side Digital Twin Execution (`POST /api/client/run`):** Runs both AI Multi-Agent and Rule-Based Baseline on the client's custom factory state and dynamically updates all Control Tower dashboards.

### Observed Client Journey Verification

Step 1 accepts CSV and XLSX drafts. Step 2 names the scenario. Step 3 exports a printable HTML summary and compares the latest local-agent outcomes with the previous or pinned run in the same browser tab. The [example files](examples) reproduce a three-order comparison with and without a coil shortage. See [measured figures](results_note.md) for both outcomes, including a case where the agents cost more.

## 9. Frontend Control Tower Views

1. **Login & Client Sign Up Page** – Local PBKDF2 + JWT authentication with one-click Client / Operator / Admin demo accounts and self-registration.
2. **Client Data & AI Journey** – 3-stage interactive wizard (Enter Factory Data → AI Pre-Flight Analysis → Dual Simulation Results & Insights).
3. **Executive Overview** – KPI cards, health/OTIF time-series area chart, 7-component cost bar chart, live simulator events.
4. **Digital Twin** – Interactive 2-line / 5-machine floor view, animated flow, radial health gauges, AI4I telemetry cards, machine event logs, and live config editor.
5. **AI Agent Control Room** – Specialist + Coordinator status cards, Claude API status banner, itemized cost comparisons and recent decision feed.
6. **Production Management** – Zoomable machine timeline, order table, priorities, QA lot status, line filter, and dynamic rerouting log.
7. **Inventory & Materials** – Raw materials, available/reserved bars, open supplier POs, shortage events.
8. **Quality & Maintenance** – Defect rates, held lots, inspection logs, PM/CM history, and 3-shift staff rosters.
9. **Simulation Lab** – Seed selector, mode switcher, interactive `+1h` / `+4h` stepping, pause/resume/reset, Auto-Play, three live shocks and a 50-seed batch runner.
10. **Performance Comparison** – Paired 50-seed OTIF trend chart, cost breakdown comparison, and Student-t 95% CI significance table.
11. **Decision History & Replay** – Filterable audit database + interactive timeline slider to replay any run step-by-step.

---

## 10. Presentation Talking Points & Anticipated Q&A

- **Q: Why use SimPy instead of random numbers on a dashboard?**
  *A:* Every metric (OTIF, defects, wear, downtime, costs) is causally generated by discrete events—order arrivals, machine resource contention, AI4I wear physics, shift technician queues, and supplier lead times—and is repeatable in local mode with the same inputs, seed and intervention times.
- **Q: How do you ensure the comparison against the rule-based baseline is fair?**
  *A:* Both modes execute on the exact same `SimulationEngine`, initial state, and isolated seeded RNG streams (`machine_rng`, `quality_rng`, `supply_rng`) across 50 paired seeds, evaluated with Student-t 95% confidence intervals.
- **Q: What happens if an AI agent hallucinates an unsafe action?**
  *A:* The backend enforces tool permissions and physical invariants independently of the AI. An attempt to dispatch a held lot, bypass a safety lockout, or overdraw stock is deterministically rejected and logged—resulting in **0 hard-constraint violations**.
- **Q: What would take MX1 from POC to production?**
  *A:* Connecting live OPC-UA/MQTT machine telemetry and ERP/MES order feeds, migrating SQLite to PostgreSQL via `DATABASE_URL`, and enabling an enterprise Anthropic API key with latency SLAs.

---

## 11. Next Steps & Roadmap

1. **Deployment readiness** requires client isolation, environment-specific credentials and access controls before hosting.
2. **5-Minute Demo Recording:** Record the walkthrough following `docs/demo_script.md` (covering Client Data Entry → Pre-Flight Analysis → Live Simulation → 50-Seed Comparison → Decision Replay).
3. **Optional Live Claude API Activation:** Set an approved `ANTHROPIC_API_KEY` in `backend/.env` to switch `ClaudeAdapter` from `local_policy_fallback` to live Anthropic tool-calling.
4. **Optional Enhancements:** Calibrate the simulation against completed shifts, isolate client workspaces and validate longer planning horizons.
