# MX1 task map

Start with [AGENTS.md](AGENTS.md) for environment setup, test commands and project constraints. This map connects user-facing behavior to the code that owns it. [Architecture and API](docs/architecture.md) covers the detailed contracts.

## Choose the execution path

The [FastAPI entry point](backend/app/main.py) initializes the database and mounts the API under `/api`. The [React entry point](frontend/src/App.tsx) selects the dashboard and shares the current simulation status. A change to one screen can involve three different ways of running the simulator.

- **Interactive run.** [SimulationManager](backend/app/services/simulation_manager.py) owns the active engine for a workspace. Reset Interactive starts a new run, advances it to hour one and waits for input. Step and disruption requests continue that run.
- **Client comparison.** `PUT /api/client/config` saves inputs. `POST /api/client/analyse` checks them. `POST /api/client/run` calls `run_client_comparison` to compare the chosen provider with fixed rules.
- **Benchmark.** `POST /api/simulation/evaluate` starts a background evaluation. [The agent runner](backend/app/evaluation/ai_runner.py) and [FIFO baseline](backend/app/evaluation/baseline.py) run paired episodes. Keep benchmark results and archived replay IDs separate from the live clock.

## Trace one change

Suppose an M2 wear spike appears on the machine card but its decision is missing from replay.

1. Reproduce it with the [isolated M2 test](backend/tests/test_upgrades.py). The full synthetic preset at seed 42 has `ORD-1001` on M2 at hour one. An empty client workspace cannot reproduce this case.
2. Check [Simulation Lab](frontend/src/pages/SimulationLabPage.tsx) and [the API client](frontend/src/services/api.ts). The request to `POST /api/simulation/disrupt` must carry the active `run_id` and `kind: "m2_spike"`.
3. Follow [routes.py](backend/app/api/routes.py) into [SimulationManager.inject](backend/app/services/simulation_manager.py). Inspect the run guard, [engine injection](backend/app/simulator/simulation_engine.py), [CoordinatorAgent.tick](backend/app/agents/coordinator_agent.py) and persisted snapshot. Check whether the proposal was new at that timestamp and whether the simulator accepted it.
4. Compare `GET /api/agents` with `GET /api/simulation/{run_id}/replay` for the same run. [Control Room](frontend/src/pages/AgentsPage.tsx) reads current decisions. [Replay](frontend/src/pages/DecisionsReplayPage.tsx) can display a different archived run.

At seed 42 in local policy mode, the test expects a `CONFLICT-M2-ORD-1001-T1` prefix, service followed by resumed production on the same order, and the same cost comparison in replay after a reset.

```powershell
.\backend\.venv\Scripts\python.exe -m pytest backend/tests/test_upgrades.py::test_m2_live_conflict_service_and_persistent_explanation -q
```

## Where to edit

| Task | Start here | Regression coverage |
| --- | --- | --- |
| Login and private plants | [Authentication](backend/app/services/auth_service.py), [workspace selection](backend/app/services/workspaces.py), [initial data](backend/app/services/data_loader.py) | [Client isolation](backend/tests/test_client_workspaces.py) |
| Orders, stock, recipes or imports | [Client page](frontend/src/pages/ClientWorkspacePage.tsx), [file preview](backend/app/services/bulk_import.py), [save and pre-flight](backend/app/services/client_service.py) | [Imports](backend/tests/test_upgrades.py), [client workflow](frontend/e2e/factory.spec.ts) |
| Dashboard, navigation or Auto-Play | [Page loading](frontend/src/App.tsx), [navigation](frontend/src/components/Layout.tsx), [shared clock](frontend/src/services/watch.ts) | [Browser flows](frontend/e2e/factory.spec.ts) |
| Production, maintenance or inventory | [Engine](backend/app/simulator/simulation_engine.py), [machine state](backend/app/simulator/machine.py), [reservations](backend/app/simulator/inventory.py), [timeline](frontend/src/components/Timeline.tsx) | [Core behavior](backend/tests/test_mx1.py), [interruptions](backend/tests/test_upgrades.py) |
| Specialist proposals and conflicts | [Agent policies](backend/app/agents), [Coordinator](backend/app/agents/coordinator_agent.py), [cost comparison](frontend/src/components/Tradeoff.tsx) | [Trade-offs and history](backend/tests/test_upgrades.py) |
| Qwen or Claude | [Local Ollama](backend/app/services/ollama.py), [Claude adapter](backend/app/agents/claude_adapter.py), [provider labels](frontend/src/components/ProviderStatus.tsx) | [Provider isolation](backend/tests/test_ollama.py), [replay and live option](frontend/e2e/ollama.spec.ts) |
| AI4I sensor alerts | [Offline training](backend/train_ai4i.py), [inference](backend/app/services/ai4i.py), [sensor panel](frontend/src/components/MaintenanceModel.tsx) | [Classifier](backend/tests/test_ai4i.py), [browser checks](frontend/e2e/maintenance.spec.ts) |
| Metrics, paired runs or saved results | [KPIs](backend/app/evaluation/metrics.py), [comparison](backend/app/evaluation/comparison.py), [archives](backend/app/evaluation/archive.py) | [Monthly runs](backend/tests/test_monthly.py), [frozen report](backend/tests/test_holdout.py), [replay](frontend/e2e/holdout.spec.ts) |

## Common sources of mistakes

- **API contracts.** Keep [Pydantic schemas](backend/app/models/schemas.py), route payloads, [TypeScript types](frontend/src/types/mx1.ts) and the API client aligned. Check [SQLAlchemy models](backend/app/models/db_models.py) and existing SQLite files when changing persistence.
- **Draft versus active plant.** Import previews edit the draft. Saving applies it. Pre-flight uses local analysis. The chosen provider takes effect when the simulation starts. Pinning stores summaries in the browser session.
- **Clock and units.** SimPy uses hours. Tool wear and cycle times use minutes. Auto-Play uses wall-clock seconds to request steps. Keep the shared timer in `useWatch`, including its in-flight guard.
- **Performance.** OTIF counts orders dispatched on time with the full good quantity, divided by all orders. Overdue unfinished work can incur late costs. Conflict card estimates are separate from actual simulated cost. Preserve both measures.
- **Data.** [AI4I](docs/ai4i.md) trains an advisory decision tree. Qwen uses existing weights. Use [synthetic inputs](data/dataset_licences.md) for development. To reproduce the published policy result, [follow the audit guide](docs/validation.md) and use [reproduce_holdout.py](backend/reproduce_holdout.py) with full Git history.
