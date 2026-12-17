# How to demonstrate MX1 to a manager

> **Current evidence** · Use the [five-minute script](manager-demo.md) and [held-out results](results_note.md) for the final presentation. Any earlier 48-hour examples and seeds 1–50 below are practice material.


Use the first five minutes for the business story. The second half covers data entry, all the controls and questions. Read the [plain-English guide](START_HERE.md) once before presenting.

## Show how MX1 uses the dataset

Open **Quality & Maintenance** and choose **Detected failure** in the AI4I panel. Expand **How the tree decided**, then switch to **Missed failure**. Use the [90-second script, results and limitations](AI4I-Manager-Guide.md). This check works before any orders are entered.

## Before the meeting

1. Open [MX1 on this PC](http://127.0.0.1:8010). If it opens, skip the start command. To start it after a restart, open PowerShell and run the two lines below. Keep that terminal open. Ctrl+C stops a server you launched in that terminal.

```powershell
Set-Location D:\MX-1
.\backend\.venv\Scripts\python.exe backend\start_demo.py
```

2. Use Chrome, one fresh tab, 100% zoom. If the browser is narrow, open the menu at top left. Use the **8010** demo. It has a separate database and uses local policies. The built-in demo accounts share one plant. Use **Client Sign Up** for a separate factory with zero orders, zero stock and a clock at 0h. Presets change saved data immediately. Use sample files only.
3. If this is a new installation or the build is missing, follow [Setup in the README](../README.md) first. No Claude account is needed.
4. Keep [orders.csv](examples/orders.csv) and [inventory.xlsx](examples/inventory.xlsx) ready in `D:\MX-1\docs\examples`. Equivalent [orders.xlsx](examples/orders.xlsx) and [inventory.csv](examples/inventory.csv) are included.

## Five-minute presentation

### 0:00–0:40 · Open with the business problem

**Say** “Imagine an urgent customer order is already being made when the assembly machine starts wearing out. Do we stop it or risk a breakdown? MX1 lets us try the decision in a virtual factory, see the cost and check the outcome.”

- On **Sign In**, click the **Client Journey** credentials to fill them, then **Sign In to Control Tower**. The demo email is `client@mx1-factory.local` and the password is `MX1Client!2026`.
- On **Client Data & AI Journey**, select **Load Full 24-Order Plant**. Wait for the form to re-enable. This sets up the repeatable example. The six-order starter already has wear on M2, so use the full plant for this exercise.

### 0:40–1:20 · Create a live problem

1. Select **Simulation Lab**. Keep seed **42** and **AI Multi-Agent (Policy Fallback)**. Press **Reset Interactive**. The clock reads **1h / 48h**. Leave Auto-Play off for now.
2. Point to **ORD-1001** on the M2 button. Click **Trigger M2 thermal / wear spike** once. The clock stays at 1h.
3. Open **Digital Twin** and select M2. The dial shows **31%** health, about **37.9%** failure risk and a queued service request. Point to the amber flow on LINE-A.

**Say** “This job was already running. I changed the machine condition during production. The maintenance specialist asked for service, and quality asked for extra checks.”

![The hour-one controller and shock buttons](screenshots/lab.png)

![The affected M2 station with the queued maintenance request](screenshots/twin.png)

### 1:20–2:05 · Explain the decision in dollars

Open **AI Agent Control Room**. Find the card beginning **CONFLICT-M2-ORD-1001-T1**. Point to the time, the two options and the winner.

| Option | What the Coordinator priced | Estimate |
|---|---|---:|
| A · Service at the next batch boundary | $475.00 service + $879.75 lost production time + $0.00 additional lateness | $1,354.75 |
| B · Defer service | $853.42 expected repair + $934.33 expected lost time | $1,787.75 |

**Say** “The model puts service at about thirteen hundred and fifty-five dollars. Waiting carries about seventeen hundred and eighty-eight dollars of expected cost. Service is cheaper by an estimated $433. The machine also crossed our reliability threshold. The model will finish the small group in progress, service M2, then continue the order.”

Scroll inside the cards to the QA decision. The Coordinator declines a preemptive hold while keeping inspection mandatory. The two inspection estimates can tie. Below are the four specialists, the Coordinator and recent proposals. A rejected suggestion is different from an actual violation.

![A mid-job maintenance comparison with the dollar amounts and winning option](screenshots/agents.png)

### 2:05–3:05 · Show the response

1. Back in **Simulation Lab**, click **Step +1h**. Open **Digital Twin** and point to M2 under maintenance. A planned stop need not create a breakdown alert.
2. Return to **Simulation Lab**, turn on **Auto-Play · 1h / sec** and switch to **Digital Twin**. Watch the clock and job cards. Open the **AI Agent Control Room** to see the feed update. Click **Stop Auto-Play** in the top bar after a few seconds.
3. Open **Production Management**. Click **LINE-A**, **Zoom 2×** and the amber M2 block. In this example the stop starts near 1.15h and ends near 2.88h. Click the cyan blocks on each side to see ORD-1001 resume. Switch back to **ALL**.

**Say** “Each row shows one machine. We can check the time lost and verify that the same order continued. The white marker shows how far the model has run.”

### 3:05–4:00 · Show a fairer comparison

1. Go to **Simulation Lab**. Click **Launch 50-Seed Paired Evaluation**. This benchmark starts independently of your disrupted run and uses the bundled sample plant. Wait for **50 / 50**.
2. Open **Performance Comparison**. Point to average delivery, operating cost, output and downtime. Each point in the line chart represents one starting seed. Use the [results sheet](results_note.md) if asked about uncertainty.

**Say** “We compared the same two methods across 50 matched scenarios. The share shipped on time and in full rose from 46.58% to 61.17%. Average modeled cost fell by roughly $11,300 per 48-hour run. The trade-off was 2.36 more machine-hours of downtime. The agents cost less in 47 of 50 trials.”

### 4:00–5:00 · Show accountability and close

1. Open **Decision History & Replay**. Select the hour-one disruption run by its ID. The experiment does not replace the interactive run. Show the timestamped event and move the slider or use **Next** until the cost card appears. Use the Maintenance Agent and Accepted Only filters for the recorded list. The slider covers the full decision sequence.
2. Point to the header. It distinguishes active breakdowns and held lots from actual rule breaches.

**Say** “We recorded zero breaches of the modeled checks in those 100 simulations. These numbers come from synthetic data and local software rules. My recommendation is a small trial using historical orders and real cost rates, with a planner reviewing every recommendation.”

## Extended walkthrough · another 6–10 minutes

### Show the other shocks and controls

- Reset the full plant again at seed 42 in local multi-agent mode. Press **Inject rush order**. Find **RUSH-001** in Production. It is urgent, quantity 10, arrival 1h, due 5h. The total changes from 24 to 25. No saved client orders change.
- Select an open supplier order, note its ID and ETA, then **Delay supplier PO**. In **Inventory & Materials**, find that ID. Its arrival moves six hours. The default PO-0004 for seals moves from 6.5h to 12.5h in the full example. Use **Step +4h** twice. It is still pending at hour 9. Step another four hours and check the delivery event. Other jobs may still run if they have stock.
- Press **Pause** to block stepping and shocks. **Resume** enables controls. Auto-Play can be started again separately. Reset starts a new run. **Run Full 48h Simulation** also starts a fresh run, so use steps or Auto-Play to keep the current shocks.
- Show **Executive Overview** for cost categories, delayed orders and events. Click either header alert count for **Quality & Maintenance**. Show a held batch, recent inspection, service history and staffing. If no lots are held, say the number is a current snapshot.
- In **Digital Twin** select a machine and **Edit Config**. Explain cycle time in minutes per unit. Choose **Cancel** to preserve the example, or save a different machine name and restore the full plant afterward.
- Compare flow visually. In **Simulation Lab** choose **Rule-Based Baseline**, seed 42, **Run Full 48h Simulation**. Open **Production Management** and inspect red repair blocks. Repeat in **AI Multi-Agent** with the same seed. Show purple moves and the rerouting log. The active chart shows one run at a time. In FIFO mode no Coordinator cards are expected.

![Example of the FIFO timeline with red breakdown windows and planned service](screenshots/timeline.png)

![The same seed with local agents, showing rerouted work in purple](screenshots/balanced.png)

### Give the client their own result

1. Open **Client Data & AI Journey** and **Load Full 24-Order Plant** again. This restores the inputs for the two examples below. Stay in this browser tab.
2. **Step 1**. Use **Import orders** to choose `docs\examples\orders.csv`. Check the three rows, including the customer with a comma. Leave inventory unchanged. Click **Save Data & Run AI Analysis**.
3. **Step 2**. Show 3 orders, 53 units and no material shortage. Name this scenario **Original**. Keep seed 42 and 48h. Click **Run Digital Twin & AI Control Tower**.
4. **Step 3**. Point out 66.67% delivery under both methods. The agents cost $32.15 more here. Click **Pin Run #1**. If you already ran a comparison, use its actual run number.
5. Click **1. Enter Factory & Business Data**. Import `docs\examples\inventory.xlsx` in **Inventory**. It changes only MAT-COIL to 10. Save and analyse again. Show the coil shortage. Name this run **Stressed**. Keep the same seed and hours and run it.
6. Show **Run #1 vs Run #2** for agent outcomes across scenarios. Then show **AI vs Rule-Based** for the second scenario alone. At seed 42, agents cost $8,256.56 and fixed rules cost $9,041.51. The $784.95 difference is within the stressed scenario. Total agent cost increased compared with Original. Avoid mixing the two comparisons.
7. Click **Export Summary Report**. Open the downloaded HTML in a browser. Press Ctrl+P and choose **Save as PDF** for a printable copy. The report covers the selected completed comparison. A [sample report from the full plant](examples/executive-summary.html) is available as a backup. The pin stays in this tab for later runs. **Unpin** returns to comparison with the immediately preceding run.
8. Optional manual example. Load **Client Starter (6 Orders)**. Add an order with a unique ID and a deadline after arrival. Edit its quantity, priority or customer and use the trash icon to remove it. In **Machines & Health** try M2 health 45 and wear 175. In **Inventory & Stock** try 25 coils. In **Products, BOM & Quality**, change a recipe amount or tier and add an 8.5% M2 QA signal with a note. Remove it if desired. Save, review risks and rerun. This example has different inputs, so read the numbers on screen.
9. To show the other entry paths, click **Sign out**, select the Operator or Admin demo credentials and sign in. Both land on Executive Overview. For registration use **Client Sign Up**, name, email and a password of at least six characters. The new client lands in Step 1. Use test data only.
10. Restore **Load Full 24-Order Plant** and **Simulation Lab → AI Multi-Agent → Reset Interactive** when finished. This prepares the next presenter.

## Questions a manager may ask

**“Is this actually AI?”**  
“The local demo uses four programmed specialists and a Coordinator. It also has an optional Claude integration. These benchmark results came from the local rules.”

**“Are the savings guaranteed?”**  
“No. We used simulated order demand, costs and machine behavior. A pilot would compare predictions with real shift records, including installation costs and stock remaining at the end.”

**“Why is downtime higher?”**  
“Downtime includes planned service. The model spent more on maintenance and inspection, but less on purchases, late fees and rework. I would validate the inventory assumptions before estimating annual savings.”

**“What if a proposal is unsafe?”**  
“The simulator checks permissions, machine availability, inventory and quality before actions take effect. A blocked action is recorded separately. A real plant still needs its own controls and engineering review.”

**“Why did no new conflict appear?”**  
“An urgent job or a supplier delay can be absorbed by spare capacity or stock. The dependable mid-job example is the full plant, seed 42, local mode, Reset Interactive, then the M2 shock at hour 1.”

**“Can we use client data today?”**  
“Use a de-identified sample in this shared prototype. Separate client storage, access controls and operational validation come before real deployment.”
