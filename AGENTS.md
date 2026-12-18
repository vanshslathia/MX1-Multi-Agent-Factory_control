# Working on MX1

MX1 is a local factory simulator. It compares decisions about maintenance, quality, scheduling and materials on two lines with five machines. SimPy determines what happens. React displays the results and FastAPI exposes the controls. No physical equipment is connected.

Use [the task map](agent.md) to find the source files and regression tests for a change. See [README](README.md) for installation, dashboard screenshots and measured results. Start with `git status --short` and preserve unrelated work.

## Local setup

Run commands from the repository root. Reuse an existing environment. For a fresh checkout use Python 3.12 and Node.js with npm. The commands below use PowerShell. On macOS or Linux use `python3.12`, `backend/.venv/bin/python` and `npm` as in the [quick start](README.md#quick-start).

```powershell
py -3.12 -m venv backend/.venv
.\backend\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
.\backend\.venv\Scripts\python.exe backend/start_demo.py
```

- The demo serves UI and API at `http://127.0.0.1:8010`. Check `/api/health`. It clears the Claude key and uses a persistent `backend/mx1_demo.db`. Loading a preset replaces saved inputs in that workspace.
- For hot reload, use separate terminals for `.\backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload` and `npm.cmd --prefix frontend run dev`. Vite proxies `/api` from port 5173. Use a single API worker because each active simulation lives in memory.
- For automated checks use the isolated test databases below. Keep credentials, SQLite files, client data, local model weights and generated test outputs out of Git. Use synthetic fixtures. Keep work local and free of paid calls unless the user requests otherwise.

## Checks

Run the narrowest relevant test while editing. For changes spanning the API, simulator and UI, run the full checks below. Build before browser tests because Playwright serves `frontend/dist` through FastAPI.

```powershell
.\backend\.venv\Scripts\python.exe -m pytest backend/tests -q
npm.cmd --prefix frontend run build
npm.cmd --prefix frontend run test:e2e
git diff --check
```

Pytest uses a temporary database. Playwright needs installed Google Chrome and a free port 18761. It starts its own server and uses a database under `.pytest_cache`. Both harnesses clear the Anthropic key. The live Qwen case is opt-in with `MX1_LIVE_OLLAMA=1` and an installed local `qwen3:4b`. [Test coverage and commands](docs/testing.md)

For documentation changes, verify relative links and filename case against tracked files. Report which checks ran, failures or skips, and whether any provider was live, simulated or replayed.

## Rules the implementation must preserve

- **Workspace isolation.** Built-in accounts share the demo. Registered clients have independent plants, runs and archives. Resolve the plant using `get_plant` or `get_plant_db` in [workspaces.py](backend/app/services/workspaces.py). Derive ownership from the authenticated user. New clients begin with machine and recipe definitions, zero stock, no orders and no history.
- **Simulator authority.** Route agent actions through `SimulationEngine.validate_and_execute_action` and `AGENT_TOOL_PERMISSIONS` in [simulation_engine.py](backend/app/simulator/simulation_engine.py). Preserve machine lockouts, stock reservations and dispatch checks for held or incomplete lots. A blocked proposal and an actual constraint violation are different outcomes.
- **Replay.** Keep run IDs, timestamps, reasoning source, proposals, decisions, validation and outcomes traceable. Preserve older saved records when adding fields. For step and disruption requests, keep guards against stale runs and overlapping mutations.
- **Provider boundaries.** The default `ai_multi_agent` runs programmed policies. `rule_based` uses FIFO and fixed service intervals. `ollama_local` uses Qwen3 4B on loopback. `claude_live` uses an optional external API that can incur charges. Preserve provider labels. Never silently substitute a controller when inference fails.
- **Evaluation.** Use identical generated inputs and seeds for paired comparisons. Keep the protocol, historical scores and published replay archives intact. The [50-month test](docs/validation.md) measures the local policy. The [Qwen example](docs/ollama.md) covers one synthetic 48-hour run. Use fresh reserved seeds for new performance claims.
