<p align="center">
  <img src="docs/screenshots/control-tower.svg" width="100%" alt="MX1 · Multi-agent factory control tower on a digital twin">
</p>

<p align="center">
  <a href="#quick-start"><strong>Quick start</strong></a> &nbsp; · &nbsp;
  <a href="#run-qwen3-4b-locally"><strong>Ollama &amp; Qwen3</strong></a> &nbsp; · &nbsp;
  <a href="#m2-maintenance-scenario"><strong>Simulation example</strong></a> &nbsp; · &nbsp;
  <a href="#screenshot-tour"><strong>Screenshot tour</strong></a> &nbsp; · &nbsp;
  <a href="#monthly-results"><strong>Results</strong></a> &nbsp; · &nbsp;
  <a href="#documentation"><strong>Documentation</strong></a>
</p>

# MX1 · Multi-Agent Factory Control Tower

MX1 simulates a two-line, five-machine factory in SimPy. Four specialist agents monitor maintenance, quality, scheduling and materials. A Coordinator resolves competing requests, and the simulator checks each action against safety, stock and quality rules.

Run the same synthetic orders under different controllers, compare delivery times and costs, and replay individual decisions. For example, when an assembly machine starts to overheat during an urgent order, MX1 records the estimated cost of servicing it now or waiting, then tracks when the machine actually stops.

![The digital twin at hour one with ORD-1001 on M2, the amber line and the machine’s 31% health dial](docs/screenshots/twin.png)

**[Watch the five-minute demo](output/MX1-demo.mp4)** · [Video captions](docs/MX1-demo.srt) · [One-page results PDF](output/pdf/MX1-Results.pdf) · [Browse all 50 test months](docs/holdout.json)

**Local running cost · ₹0 incremental.** The recorded tests used existing hardware, open-source libraries and synthetic data. The local policy and Ollama modes require no paid APIs or cloud services. The video uses the local policy and includes offline narration and captions.

## Quick start

Use **Python 3.12** and **Node.js with npm**. The local demo serves the website and API from one process. It needs no external AI account.

```sh
git clone https://github.com/vanshslathia/MX1-Multi-Agent-Factory_control.git
cd MX1-Multi-Agent-Factory_control
```

**Windows · PowerShell**

```powershell
py -3.12 -m venv backend\.venv
.\backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
.\backend\.venv\Scripts\python.exe backend\start_demo.py
```

<details>
<summary><strong>macOS or Linux</strong></summary>

```sh
python3.12 -m venv backend/.venv
backend/.venv/bin/python -m pip install -r backend/requirements.txt
npm --prefix frontend ci
npm --prefix frontend run build
backend/.venv/bin/python backend/start_demo.py
```

</details>

Open **[localhost:8010](http://127.0.0.1:8010)**, click **Client Journey** to fill the demo credentials, then **Sign In to Control Tower**. Operator and Admin open the executive dashboard. Press `Ctrl+C` in the terminal to stop the server.

> [!IMPORTANT]
> This is a local proof of concept. The demo uses `backend/mx1_demo.db`. The three built-in accounts share the demo plant. **Client Sign Up** opens a separate factory for each registered account with no orders, stock, alerts or run history. Equipment, product recipes and reorder settings are provided. Presets replace inputs in the current factory only. Use sample data only. The held-out monthly results use programmed local policies. The optional Claude integration was not used in these experiments.

## Run Qwen3 4B locally

**[Ollama setup guide](docs/ollama.md)** · [Download the paired replays](data/examples/EVAL-9ccf094c3e914bf78d3e6a9d7d606933.zip) · [See the test record](docs/testing.md)

One local model takes five roles. The four specialists review actions for maintenance, quality, scheduling and materials. Qwen then acts as Coordinator and decides which actions to approve or defer. MX1 supplies the tool arguments, calculates the dollar estimates and checks each action against simulator constraints.

| Control mode | What makes the decisions | Access |
| --- | --- | --- |
| Local policy · default | Programmed specialist and Coordinator rules | Included with MX1 |
| Ollama · Qwen3 4B | Local language model with structured choices | Local server and model weights |
| Claude API | Anthropic tool calls | Optional external credentials, charges may apply |
| FIFO baseline | Oldest eligible order first and fixed service intervals | Included with MX1 |

### Try the live M2 conflict

1. With [Ollama](https://ollama.com/download) running on the backend computer, use `ollama pull qwen3:4b` to install the model. MX1 checks `127.0.0.1:11434`. The local path needs no API key.
2. In the shared demo account, select **Client Data & AI Journey → Load Full 24-Order Plant**. This replaces the demo inputs.
3. In **Simulation Lab**, set seed **42**, choose **Ollama · Qwen3 4B (Local)**, and click **Reset Interactive**. Keep Auto-Play off.
4. At hour 1, click **Trigger M2 thermal / wear spike**. Open **AI Agent Control Room** to see the specialist votes, Coordinator choice and simulator outcome.

![Simulation Lab with Qwen3 4B installed and the M2 disruption available](docs/screenshots/ollama-local-lab.png)

In this live example, Qwen chose service at the next safe batch boundary. The simulator estimated **$1,354.75** for service and **$1,787.75** for waiting. The $433 difference is an estimate for this decision.

![The Qwen Coordinator chooses service for M2 while ORD-1001 is running](docs/screenshots/ollama-local-votes.png)

### Qwen results for one 48-hour run

In a separate comparison without the injected shock, both controllers received the same **24 synthetic orders** at seed **42**. Qwen delivered four more orders on time and reduced simulated cost by **$19,382.31**.

| Measure | FIFO | Qwen3 4B |
| --- | ---: | ---: |
| Complete orders delivered on time | 11 of 24 | **15 of 24** |
| On-time and in-full delivery | 45.83% | **62.50%** |
| Simulated operating cost | $58,167.44 | **$38,785.13** |
| Machine downtime | 26.82 h | **21.91 h** |
| Breakdowns | 6 | **3** |
| Recorded hard-constraint violations | 0 | 0 |

The run took about **224 seconds** after warm-up on a laptop with a 4 GB RTX 3050. Qwen made 126 local calls. Of 159 candidate actions, 96 executed and 63 were rejected. The rejected actions included two reservations blocked by the simulator because stock was insufficient.

**Replay without installing Ollama.** Open **Decision History & Replay → Replay Qwen3 4B**. Select **Next** to inspect the decisions, or **Replay matched FIFO** to review the baseline. Both replays ship with the app.

![Qwen3 replay at seed 42 showing the recorded observation, decision and tool outcome](docs/screenshots/ollama-replay.png)

> **Scope of the evidence** · This is one Qwen practice case. The [50-month held-out results](#monthly-results) and five-minute recording use the original local policy. The Qwen example carries no claim about performance across 50 months.

## AI4I maintenance check

Open **Quality & Maintenance → Detected failure → How the tree decided**. The classifier reads five sensors and shows the comparisons behind each alert. Try **Missed failure** or edit torque in the panel without affecting your factory.

The decision tree trained on 8,000 synthetic UCI readings. On 2,000 held-out readings, MX1 flagged **44 of 61 failures** with **3 false alarms**. It withheld a verdict on 16 readings outside the training range, including three failures. This checks current readings independently of the simulator's maintenance policy. [Model training, test cases and limitations](docs/ai4i.md)

![MX1 explaining an AI4I alert for a held-out power failure](docs/screenshots/ai4i-evidence.png)

## M2 maintenance scenario

| Step | Action | Expected behavior |
| --- | --- | --- |
| 1 | **Client Data & AI Journey** → **Load Full 24-Order Plant** | The full preset gives M2 a job at hour one. |
| 2 | **Simulation Lab** → seed `42` → **AI Multi-Agent (Policy Fallback)** → **Reset Interactive** | Wait for `1h / 48h` and `ORD-1001`. Leave Auto-Play off. |
| 3 | **Trigger M2 thermal / wear spike** → **Digital Twin** | M2 drops to 31% health while the customer order is in progress. |
| 4 | **AI Agent Control Room** → `CONFLICT-M2-ORD-1001-T1…` | Compare the two costs and the reliability threshold. |
| 5 | **Simulation Lab** → **Step +1h** → **Auto-Play** | Watch M2 return to production. Stop near hour six using the header. |
| 6 | **Production Management** → **LINE-A** → **Zoom 2×** | Select the amber stop and check the order ID on both sides. |

![The Coordinator estimates $1,354.75 for service and $1,787.75 for deferral](docs/screenshots/decision.png)

**Why service won.** The simulator priced service at $475 plus $879.75 in lost time. Waiting carried an estimated $853.42 in repairs and $934.33 in lost time. The difference was **$433 in expected cost**. M2 also crossed the reliability threshold. The machine finished its current group of units, stopped from 1.15h to 2.88h and resumed the same order.

![M2 maintenance at hour six with the production blocks on each side of the service window](docs/screenshots/pm.png)

**Two more experiments.** Reset the full plant, inject a rush order and find `RUSH-001` due at 5h. Then delay supplier order `PO-0004` and watch its expected arrival move from 6.5h to 12.5h. Use steps or Auto-Play to continue. **Run Full** starts a new run.

## Monthly results

**Local agents improved on-time delivery and lowered cost in all 50 held-out pairs.** SimPy ran each synthetic month twice. Each controller started from the same generated plant, seed and 360 orders. The baseline schedules service every ten runtime hours and chooses the oldest eligible order first.

| Monthly measure | Fixed rules | Local agents | Difference and paired 95% interval |
| --- | ---: | ---: | ---: |
| Orders on time and in full | 18.43% | 58.37% | +39.94 percentage points [+37.82, +42.06] |
| Total simulated cost | $1,544,746 | $859,129 | −$685,617 [−$709,564, −$661,670] |
| Machine downtime | 351.63 h | 378.86 h | +27.23 h [+18.52, +35.95] |
| Defect rate | 7.27% | 5.50% | −1.78 percentage points [−1.89, −1.66] |

The [frozen protocol](docs/holdout-protocol.json) at commit `c12774f` reserved seeds **73001–73050**. All 100 replays passed verification, with **zero recorded hard-constraint violations**. A full repeat matched all 50 rows. Practice seeds 1–50 are excluded from these figures.

**Where the agents lost.** Downtime increased in 40 months. For seed 73044, agents had 74 breakdowns compared with 58 under fixed rules. Late delivery penalties drive the cost result. Removing those fees from the same bills leaves agent costs about **$90,191 higher** per month. Actual plant costs and safety require separate validation.

Open **Performance Comparison → Held-out test · 50 months**. Choose **Inspect agents** or **Inspect FIFO** to review the largest downtime gap. Each row also links to both replays.

![The held-out comparison with delivery, cost, downtime and replay links](docs/screenshots/held-out-comparison.png)

[Results and limitations](docs/results_note.md) · [Generator and audit guide](docs/validation.md) · [All 100 replay logs and inputs](data/validation/EVAL-3e9719971f794671ab3e7d7615d82666.zip)

## Screenshot tour

The screenshots show synthetic examples from several builds. Expand a section to explore the interface. The [held-out test](#monthly-results) contains the scored results.

<details>
<summary><strong>01 · Sign in, register and navigate on mobile</strong></summary>

The Client Journey opens the data workspace. Operator and Admin start on the dashboard. The mobile menu exposes the same ten views.

<p align="center">
  <img src="docs/screenshots/login.png" width="35%" alt="Sign-in form and sample accounts">
  <img src="docs/screenshots/signup.png" width="35%" alt="New client registration">
  <img src="docs/screenshots/mobile.png" width="23%" alt="Mobile navigation drawer">
</p>

</details>

<details>
<summary><strong>02 · Client Data &amp; AI Journey — orders, machines, inventory and recipes</strong></summary>

Start with six or 24 orders, or bring a sample spreadsheet. Order imports replace the draft list. Inventory imports update matching materials. Review the preview before saving.

![Factory name, quality threshold, presets and bulk import controls](docs/screenshots/client.png)

| Sample input | CSV | Excel |
| --- | --- | --- |
| Three customer orders, 53 units | [orders.csv](docs/examples/orders.csv) | [orders.xlsx](docs/examples/orders.xlsx) |
| Set copper coil stock to ten | [inventory.csv](docs/examples/inventory.csv) | [inventory.xlsx](docs/examples/inventory.xlsx) |

![Three imported orders and their deadlines](docs/screenshots/orders.png)

**Equipment and stock** · Edit the initial wear, speed, cycle time, stock, reorder thresholds and purchasing costs.

![Machine inputs for all five stations](docs/screenshots/machineTable.png)
![Six raw materials and their reorder settings](docs/screenshots/stock.png)

**Recipes and inspection data** · The bill of materials tells MX1 how many parts each product needs. Add observations from quality inspections to model an existing issue.

![Product recipes and a quality observation for M2](docs/screenshots/qualityInput.png)

</details>

<details>
<summary><strong>03 · Pre-flight analysis, scenario pinning and executive export</strong></summary>

Import the three orders first. Run `Original` with the default inventory, pin it and repeat as `Stressed` with the inventory spreadsheet. With 10 coils available and 20 required, pre-flight flags a shortage before production starts.

![Pre-flight checks for machine risk, material shortages and line workloads](docs/screenshots/preflight.png)

**Two comparisons answer different questions.** The pinned view shows how the agents performed when stock changed. The cost chart compares agents with fixed rules for the current scenario.

![Completed client simulation and dashboard shortcuts](docs/screenshots/summary.png)
![Original and Stressed results pinned side by side](docs/screenshots/pin.png)
![Cost categories and the decisions behind the Stressed run](docs/screenshots/clientCosts.png)

Choose **Export Summary Report** to download printable HTML. Open it in your browser and choose **Print → Save as PDF**. This [sample executive report](docs/examples/executive-summary.html) covers the full 24-order plant.

<img src="docs/screenshots/report.png" width="75%" alt="Full plant executive report with a KPI table and model assumptions">

</details>

<details>
<summary><strong>04 · Executive Overview — delivery, cost and production</strong></summary>

Review output, customer deadlines, machine use, stock alerts and the largest expense categories. The mode beside the seed identifies the controller. This 48-hour example uses the default local policy at seed 42.

![Executive dashboard with 485 units, 83.33% OTIF and the cost chart](docs/screenshots/overview.png)

</details>

<details>
<summary><strong>05 · Digital Twin — machine health and configuration</strong></summary>

[View the complete plant](docs/screenshots/twin.png). LINE-A prepares, assembles and packages. LINE-B processes and inspects. Select a station to read wear, torque, rotation speed, power, temperature gap and service history.

![M2 readings and the event that caused the wear spike](docs/screenshots/machineDetail.png)
![Machine editor for name, rated capacity and cycle time](docs/screenshots/edit.png)

</details>

<details>
<summary><strong>06 · AI Agent Control Room — proposals, conflicts and outcomes</strong></summary>

Inspect the [full control room](docs/screenshots/agents.png) or the [itemized M2 comparison](docs/screenshots/decision.png). The active policy source appears alongside the agents. The feed records what each specialist requested and how the Coordinator responded.

![Four specialists and the Coordinator showing recent observations](docs/screenshots/staff.png)
![Decision feed with accepted and rejected requests](docs/screenshots/feed.png)

</details>

<details>
<summary><strong>07 · Simulation Lab — live disruptions and Auto-Play</strong></summary>

Advance one or four hours, pause, resume or watch at roughly one simulated hour per second. All three disruptions affect the current interactive run.

![Seed, control mode, stepping and the disruption panel](docs/screenshots/lab.png)
![Rush order and delayed supplier delivery at hour one](docs/screenshots/rush.png)

The persistent header separates active failures and held lots from actual rule violations. Stop Auto-Play from any live dashboard.

![Live clock, shield, alerts and Stop Auto-Play](docs/screenshots/shield.png)

</details>

<details>
<summary><strong>08 · Production Management — compare FIFO and agent scheduling</strong></summary>

Each row is one machine. Cyan means production, violet marks rerouted orders, amber marks planned service and red marks breakdowns. These two runs used the same initial plant and seed 42.

**Fixed intervals and first in, first out (FIFO)**

![Baseline Gantt chart showing breakdown windows](docs/screenshots/timeline.png)

**Local agents and line balancing**

![Gantt chart with rerouted orders and scheduled service](docs/screenshots/balanced.png)

Select a time block to identify the order, then inspect its deadline, good quantity, quality outcome and line changes.

![Order table with line assignments and dispatch times](docs/screenshots/schedule.png)
![Timestamped line changes](docs/screenshots/moves.png)

</details>

<details>
<summary><strong>09 · Inventory, quality, maintenance and shifts</strong></summary>

Stock already reserved for another job is unavailable for new work. Review incoming purchase orders, supplier lead times and replenishment events before deciding to expedite.

![Inventory balances, suppliers and replenishment history](docs/screenshots/inventory.png)

**Quality & Maintenance** combines inspection records, active holds, service history and technician coverage by shift. Held lots cannot ship until cleared.

![Inspections, maintenance history and shift rosters](docs/screenshots/qa.png)

</details>

<details>
<summary><strong>10 · Performance Comparison and Decision History</strong></summary>

Choose **Quick demo** for a 48-hour comparison or **Full month** for the 720-hour protocol. The second screenshot shows the short experiment. [See the monthly dashboard](docs/screenshots/monthlyResults.png) for the longer run.

![Benchmark duration and paired evaluation controls](docs/screenshots/monthlyLab.png)
![Short experiment with per-seed OTIF, cost categories and statistical intervals](docs/screenshots/compare.png)

Use the slider, **Next**, **Prev** or **Show in replay** to revisit one decision. Each archived benchmark episode also has a **Download full replay (JSON)** button.

![Interactive disruption replay showing the saved event](docs/screenshots/replay.png)
![Archived monthly replay of seed 50 with the download control](docs/screenshots/monthlyReplay.png)

</details>

## How it works

```mermaid
flowchart LR
    UI["React control tower"] --> API["FastAPI"]
    API --> T["SimPy factory"]
    API --> D["AI4I sensor tree · advisory"]
    API --> R["Frozen synthetic reports and logs"]
    T -->|Observations| S["Maintenance · Quality<br/>Scheduling · Materials"]
    S -->|Proposals| C["Coordinator"]
    Q["Optional Qwen3 4B via local Ollama"] -->|Specialist votes| S
    Q -->|Approve or defer| C
    C -->|Tool request| V{"Permissions and<br/>plant constraints"}
    V -->|Allowed| T
    V -->|Outcome| L["Decision history"]
    T -->|Events and KPIs| L
    L -->|Replay| UI
```

| Specialist | Watches | Can request |
| --- | --- | --- |
| Maintenance | Health, wear and failure risk | Service, emergency repair or lockout |
| Quality | Defects, inspection results and held lots | Inspection, hold or verified release |
| Scheduling | Deadlines, remaining work and line load | Priority change, rerouting or dispatch |
| Materials | Stock, reservations, recipes and inbound supplies | Reserve parts or request replenishment |

The **Coordinator** compares competing requests. A separate [simulator gateway](backend/app/simulator/simulation_engine.py) enforces permissions, material availability, machine lockouts and dispatch rules. A rejected proposal is recorded separately from an observed violation.

- **Interface** · React 19, TypeScript, Vite, Tailwind CSS, Recharts and Lucide. [Browse the pages](frontend/src/pages).
- **Simulation** · Python 3.12, FastAPI, SimPy, Pydantic, SQLite and SQLAlchemy. [Explore the simulator](backend/app/simulator) and [agent policies](backend/app/agents).
- **Evaluation** · NumPy's seeded random streams, SciPy paired intervals and compressed replay archives. [Inspect the experiment](backend/app/evaluation).
- **Data** · The orders, bills of materials, rosters and prices are synthetic. The five failure mechanisms draw on Stephan Matzka's *AI4I 2020 Predictive Maintenance Dataset* (UCI, CC BY 4.0). [Attribution and generation method](data/dataset_licences.md).

## Verify the project

Run these commands from the repository root after setup. The browser suite requires Google Chrome and a free local port `18761`. It runs the monthly experiment in an isolated test environment.

```powershell
.\backend\.venv\Scripts\python.exe -m pytest backend\tests -q
npm.cmd --prefix frontend run build
npm.cmd --prefix frontend run test:e2e
```

To include the live local model workflow, start Ollama with Qwen3 4B installed and set the following flag before running Playwright.

```powershell
$env:MX1_LIVE_OLLAMA = "1"
npm.cmd --prefix frontend run test:e2e
```

| Verified locally | Result |
| --- | --- |
| Python backend | 48 tests passed |
| Chrome end-to-end | 11 workflows passed, including the live Qwen3 run |
| TypeScript and Vite production build | Passed |
| Frozen local-policy benchmark | All 100 replays verified |

The [test record](docs/testing.md) covers the live M2 disruption, client report export, replay, invalid model responses and simulator safeguards. Claude routing was tested with a stub. No paid requests or physical factory connections were used.

<details>
<summary><strong>Reproduce the monthly results or audit the published archive</strong></summary>

```powershell
.\backend\.venv\Scripts\python.exe backend\reproduce_holdout.py
.\backend\.venv\Scripts\python.exe backend\verify_monthly.py data\validation\EVAL-3e9719971f794671ab3e7d7615d82666.zip
```

The first command uses the frozen Git revision to create a new archive. It requires the full repository history. The second verifies the included reference archive. Substitute the new ZIP path to verify your own run. The [audit guide](docs/validation.md) describes the inputs, decision records and checks.

</details>

<details>
<summary><strong>Run the backend and frontend separately during development</strong></summary>

Use separate PowerShell terminals from the repository root.

```powershell
.\backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload
```

```powershell
npm.cmd --prefix frontend run dev
```

Open [localhost:5173](http://127.0.0.1:5173). Vite proxies `/api` to port 8000. Use one server worker for the in-memory plant. See [configuration options](backend/.env.example). Keep personal keys in an untracked environment file. Before any wider deployment, replace demo credentials and development secrets, separate client data and validate the simulator against real records.

</details>

## Documentation

| Topic | Resources |
| --- | --- |
| Factory workflow | [User guide and glossary](docs/START_HERE.md) · [M2 maintenance scenario](#m2-maintenance-scenario) |
| System design | [Architecture and API](docs/architecture.md) · [Controller options](#run-qwen3-4b-locally) |
| Model integration | [Ollama and Qwen3 4B](docs/ollama.md) · [AI4I decision tree](docs/ai4i.md) |
| Data and reports | [Sources and licences](data/dataset_licences.md) · [Import examples](docs/examples) · [Sample report](docs/examples/executive-summary.html) |
| Evaluation | [Held-out protocol and replay](docs/validation.md) · [Results and limitations](docs/results_note.md) · [Practice benchmark](docs/monthly.md) |
| Testing | [Test coverage and verification](docs/testing.md) · [Run the checks](#verify-the-project) |

<p align="center"><a href="#quick-start">Quick start</a> &nbsp; · &nbsp; <a href="#screenshot-tour">Back to the gallery ↑</a></p>
