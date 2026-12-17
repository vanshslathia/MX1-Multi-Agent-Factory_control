# MX1 in five minutes

[Download the recording](../output/MX1-demo.mp4) · [Transcript with timestamps](MX1-demo.srt) · [One-page result](../output/pdf/MX1-Results.pdf) · [Detailed controls](demo_script.md)

## Before the meeting

1. Follow the [local setup](../README.md#quick-start). Run `backend/start_demo.py` with the backend virtual environment. Open [the local demo](http://127.0.0.1:8010) in a private Chrome window at desktop width.
2. Use the prefilled **Client Journey** demo account. This walkthrough replaces that account's shared sample inputs. Keep your private account and client records out of the demonstration.
3. Leave **Auto-Play** off, choose **AI Multi-Agent (Policy Fallback)** and keep interactive seed **42**. The full 24-order preset makes the assembly job appear at hour one. The independent 50-month results are already included. No background benchmark or external key is needed.

The recording shows the running application with automatic clicks, offline computer narration and captions. The first example illustrates the controls. Only the reserved test months count towards the result.

## Clicks and exact words

| Time | What to do | What to say |
| --- | --- | --- |
| 00:00 | **The decision**<br>Show Sign In and the synthetic demo label. | “Ashish, imagine an urgent order is running and its machine needs service. Can we protect delivery and still work safely?” |
| 00:10 | **Local demo**<br>Sign In to Control Tower → Load Full 24-Order Plant. | “This is a local factory simulation. I’m using the shared demo account and loading twenty-four synthetic orders. No client records are involved.” |
| 00:20 | **Orders and equipment**<br>Look at order quantities, deadlines and priority. Open Machines & Health. | “Each order has a quantity and a deadline. Five machines on two lines have different speeds, wear levels and repair costs.” |
| 00:30 | **Stock and recipes**<br>Open Inventory & Stock, then Products, BOM & Quality. | “These are the available parts. The bill of materials is a recipe showing exactly how many parts each finished unit needs.” |
| 00:40 | **Pre-flight checks**<br>Save Data & Run AI Analysis. | “Before production starts, four specialists check delivery, stock, maintenance and quality. They use programmed local policies. Claude is disconnected.” |
| 00:50 | **Two approaches**<br>Run Digital Twin & AI Control Tower, then Export Summary Report. | “We give both controllers the same starting conditions. I can download a summary of this practice run for review.” |
| 01:00 | **Operational view**<br>Open Executive Overview. | “This dashboard shows the active simulation. Here I look at completed orders, production and operating costs. The scored test comes later.” |
| 01:10 | **Hour one**<br>Simulation Lab → seed 42, local multi-agent mode → Reset Interactive. Leave Auto-Play off. | “Let’s start again using seed forty-two. A seed makes the example repeatable. We stop at hour one with a job running.” |
| 01:20 | **Digital twin**<br>Open Digital Twin. Point out M2 on LINE-A. | “This is our digital twin, a working copy of the factory. Watch the assembly machine, M two, while it is processing an order.” |
| 01:30 | **Live disruption**<br>Simulation Lab → Trigger M2 thermal / wear spike. Check ORD-1001. | “I’m adding heat and wear during production. Maintenance wants to stop for service, but scheduling wants to protect the deadline.” |
| 01:40 | **The conflict**<br>AI Agent Control Room → locate CONFLICT-M2-ORD-1001-T1. | “Here is the conflict recorded at hour one. The coordinator compares planned service with the expected repair and downtime costs of waiting.” |
| 01:50 | **The choice**<br>Point to the two totals, Winner and the execution outcome. | “Service is estimated to cost four hundred and thirty-three dollars less. The simulator queues it at the next safe batch boundary.” |
| 02:00 | **Check execution**<br>Simulation Lab → Step +4h → Production Management. | “Now I advance four hours. The production timeline shows when each machine actually worked and when it stopped for service.” |
| 02:10 | **Trace a job**<br>Select the M1 block for ORD-1001, then LINE-B. | “Click a block to trace one order. Filter by line to see what was running elsewhere during the same period.” |
| 02:20 | **Material limits**<br>Open Inventory & Materials. | “Stock and incoming deliveries are separate. A purchase order tells us what is coming. The simulator checks materials before allowing production.” |
| 02:30 | **Sensor model**<br>Quality & Maintenance → AI4I maintenance model. | “We also trained a small decision tree on eight thousand synthetic sensor readings from the U C I predictive maintenance dataset.” |
| 02:40 | **A correct alert**<br>Detected failure → How the tree decided. | “This test reading triggered an alert. We can follow the exact sensor checks and compare the prediction with the recorded failure.” |
| 02:50 | **A missed failure**<br>Choose Missed failure. Point to the recorded overstrain. | “The tree caught forty-four of sixty-one failures on unseen readings. Here it missed an overstrain failure. A quiet screen cannot guarantee safety.” |
| 03:00 | **A false alarm**<br>Choose False alarm. Point to the recorded no-failure label. | “Here the tree raised an unnecessary alert. We recorded three false alarms. The tree advises a reviewer and cannot override the simulator.” |
| 03:10 | **Practice settings**<br>Simulation Lab → Full month → Stress. Leave Launch 50 untouched. | “For practice we can change plant difficulty. Stress gives us larger batches and less stock. The final test used a separate set of seeds.” |
| 03:20 | **Held-out test**<br>Performance Comparison → Held-out test · 50 months. | “Here are fifty previously reserved months. We simulated each twice, giving local agents and fixed rules identical starting conditions and orders.” |
| 03:30 | **Delivery**<br>Point to Average OTIF and the first paired results. | “On time and in full means the complete order met its deadline. Agents achieved about fifty-eight percent, compared with eighteen percent for fixed rules.” |
| 03:40 | **Cost**<br>Point to Average Total Operational Cost. | “Agents cost about six hundred and eighty-six thousand simulated dollars less per month. All fifty pairs improved on both delivery and cost.” |
| 03:50 | **The downside**<br>Point to Where the agents lost. | “Downtime increased in forty months, averaging twenty-seven extra machine-hours across all fifty. In the worst gap, agents had sixteen more breakdowns.” |
| 04:00 | **Agent replay**<br>Inspect agents → Next. Check seed 73044 and the decision reasons. | “This is the month with the largest downtime gap. I can step through what was proposed, what was chosen and what actually happened.” |
| 04:10 | **Baseline replay**<br>Replay run → 720h, seed 73044, FIFO in the held-out group → Download full replay. | “Here is the same month using fixed service intervals and first-in, first-out scheduling. Both decision logs are available for review.” |
| 04:20 | **Cost assumptions**<br>Performance Comparison → Held-out test. Point to Late fees drive the savings. | “Late penalties drive the savings. Remove those fees from the same bills and agents cost about ninety thousand dollars more per month.” |
| 04:30 | **Uncertainty**<br>Scroll to the statistical summary. Point to the two 95% intervals. | “These intervals show how precise our average differences are across simulated months. Both favor the agents under these assumptions.” |
| 04:40 | **Safety checks**<br>Return to the summary. Point to the report’s Hard Constraint Violations badge. | “All one hundred runs recorded zero hard constraint violations. This is evidence about the simulator. It cannot certify safety on real equipment.” |
| 04:50 | **Recommendation**<br>Close on the results and downside cards. | “My recommendation is to validate downtime and late fees against approved factory records before any pilot. This local demonstration incurred no additional spend.” |

## Questions from Ashish

- **How fair was the comparison?** “Each pair starts from the same generated plant, order book and random seeds. We froze the policy and generator before scoring. We counted every order and every seed. Each controller can change what happens next.”
- **Why were more machines down?** “In seed 73044 the agents dispatched 360 orders against 311. They had 78.1 more machine-hours of breakdowns and 3.2 more of planned maintenance. This identifies where the gap comes from. We still need to test how much is explained by workload.”
- **Can we put a savings number in a proposal?** “These are modeled dollars. We need the actual contracts, downtime costs, throughput and supplier history to estimate business value.”
- **Is it Claude?** “The four specialists and coordinator use local decision rules. The separate tree is trained on public sensor data. We have not evaluated Claude.”
- **What is next?** “Get written data approval and replay historical jobs in read-only mode. A plant engineer should review missed faults, delivery targets and safety controls before any automation.”

## Repeat the automated walkthrough

The [browser script](../frontend/scripts/record-demo.cjs) is restricted to a disposable local instance on port 18770. After building the frontend, use the following PowerShell commands from the repository root. This captures raw browser footage. The supplied MP4 also includes offline narration and captions.

```powershell
New-Item -ItemType Directory -Force tmp | Out-Null
$env:DATABASE_URL = "sqlite:///tmp/demo-capture-$PID.db"
$env:ANTHROPIC_API_KEY = ""
.\backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 18770
```

In another terminal at the project root, run the rehearsal or the recording.

```powershell
node frontend/scripts/record-demo.cjs --check
node frontend/node_modules/playwright/cli.js install ffmpeg
node frontend/scripts/record-demo.cjs
```

Raw browser video goes to `tmp/recording/capture.webm`. Close the disposable server with Ctrl+C. The MP4 uses no external filming, paid voices or customer data.
