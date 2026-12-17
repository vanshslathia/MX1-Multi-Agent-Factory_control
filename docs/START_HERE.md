# MX1 in everyday words

> **Current evidence** · Use the [five-minute script](manager-demo.md) and [held-out results](results_note.md) for the final presentation. Any earlier 48-hour examples and seeds 1–50 below are practice material.


**New to predictive maintenance?** Try [the AI4I walkthrough](AI4I-Manager-Guide.md) for a five-sensor example, an honest look at missed alerts, and a manager script.

**The whole idea in one sentence**  
MX1 lets a manager try a factory decision on a computer, see what it might cost and check what could go wrong before changing a real shift.

Start with the [click-by-click demo and manager script](demo_script.md). Use the [results sheet](results_note.md) for measured numbers and the [test record](testing.md) for evidence.

## 1. Think of a small factory

A customer orders 20 parts by hour 8. The factory needs metal, coils, seals and packaging. A machine starts wearing out. If the team stops to service it, the order may be late. If they continue, the machine may break. If they ship 19 good parts, they have still missed the promise.

MX1 represents that problem in a **digital twin**, a computer model of the factory. **Control tower** means one place to see orders, stock, equipment, problems and decisions. **Simulation** means trying a situation in that model. **Live** means the model is changing while you watch. No physical equipment is connected.

The sample plant has two production lines. LINE-A sends parts through M1 for raw processing, M2 for assembly and M3 for packaging. LINE-B uses M4 for component processing and M5 for final inspection. A job uses its assigned route. A queued job can change to another compatible line. An agent cannot teleport a half-made part to another machine.

## 2. Follow one order from start to finish

1. **Enter the promise.** Give it an ID, product, quantity, priority, line, arrival time, deadline and customer. An order that has yet to arrive is pending. An arrived order waiting its turn is queued.
2. **Check the recipe.** The bill of materials (BOM) lists the ingredients for one unit. Twenty AX100 parts need 20 coils. If you only have ten, you are short ten.
3. **Set stock aside.** Reserved stock belongs to a job. Available stock equals stock on the shelf minus reservations. When work starts, the factory uses the reserved stock. A purchase order asks a supplier to deliver more.
4. **Choose the next job.** The rule-based method takes the oldest ready order first. The local agents consider urgency and how much spare time remains. They may move waiting work away from a busy line.
5. **Make the parts.** Each machine works in groups of up to five units. Work consumes time, wears tools and can lead to a breakdown. The model also tracks staff shifts, repair crews and inspections.
6. **Check quality.** QA counts bad units. A lot above the configured limit gets held. Smaller defects also need correction. The model charges for rework and restores the good quantity. Held or incomplete orders cannot ship.
7. **Dispatch and measure.** Dispatch means the order left the factory. Both the time and full quantity count. The manager can review costs, late orders and the decision history.

## 3. Who makes the decisions?

An **agent** is a software specialist. In the default local mode, each follows programmed rules. The word AI on the screen describes this multi-agent approach. No language model is required for the measured results.

| Team | What it asks | What it can do |
|---|---|---|
| Maintenance | Could a machine fail? | Request planned service, emergency repair or lockout. |
| Quality | Could bad parts reach a customer? | Ask for another check, hold a batch or release it after rework. |
| Scheduling | What should run next? | Raise priority, move a waiting job or dispatch a ready order. |
| Materials | Will we run out? | Reserve stock or request a purchase. |
| Coordinator | Which proposals can work together? | Compare alternatives, accept or reject proposals and send approved actions for validation. |

A **proposal** is a suggestion. A **conflict** means two goals compete. A **trade-off** is what you gain and give up. **Validation** is a separate check that an approved action is allowed. A rejection can be a good outcome. Blocking a bad action protects the plant.

## 4. Every screen and what to say

| Screen | What to show | What to tell a manager |
|---|---|---|
| Sign In / Client Sign Up | Fill a demo account or register. Clients start in data entry. Operators and admins start in Overview. | “Different users can enter the same demonstration plant. Separate customer environments would be needed for a rollout.” |
| Client Data & AI Journey | Step 1 has order entry, machine settings, inventory, product recipes and quality signals. Import a CSV or Excel file, inspect the rows and save. | “We can try the client's order book without typing each row.” |
| Step 2 | Check machine risks, required stock, line workload and potential conflicts. Set a scenario name, seed and hours. | “We can spot missing materials before we commit to a deadline.” |
| Step 3 | Read agent results beside fixed rules. Pin a run, rerun with one input changed and compare the two agent results. Export the printable report. | “One comparison tests the decision method. The other tests what changed between scenarios.” |
| Executive Overview | View good units, orders, on-time delivery, costs, machine use and alerts. Look at the trend, cost categories and recent events. | “This is the business impact in one place. I will start with delivery and cost.” |
| Digital Twin | Select any of five machine cards. Read the health dial, failure risk, job progress, tool wear, speed, heat, events and repair history. Edit Config changes the name, capacity or cycle time. | “We can see where the issue starts. Cycle time controls processing speed in the model. Capacity is a displayed configuration value.” |
| AI Agent Control Room | Read the two options, cost items, winner, reason, validation and outcome. Scroll for each specialist's last observation and the recent feed. | “We can explain a decision in dollars. A reliability rule can take priority over the lowest estimate.” |
| Production Management | Filter lines. Hover, focus or click timeline blocks and zoom. Review the order table and reroute history. | “This is what ran on each machine. Gaps show idle or future time. Queued orders have no invented start time.” |
| Inventory & Materials | Compare on-hand, reserved and available amounts. Find low stock, open POs, delivery times, supplier reliability, purchases and holding costs. | “Buying early can protect delivery but ties up money in stock.” |
| Quality & Maintenance | Check held lots, defect rate, inspection history, repairs and staffing by shift. | “Finishing production and being cleared to ship are different events.” |
| Simulation Lab | Pick seed and control mode. Reset to hour 1, step, pause, resume, watch automatically, inject a shock, run 48 hours or launch a benchmark. | “We can interrupt a real job inside the model and watch the response.” |
| Performance Comparison | Read the paired averages, line chart, cost bars and uncertainty ranges. | “We repeated the comparison on 50 variations of the sample plant. Outcomes varied by run.” |
| Decision History & Replay | Select a run and filter its decision list by specialist or outcome. Use Prev, Next or the slider for the full sequence. Injected shocks appear with timestamps. | “We can go back to the evidence and check what actually happened.” |

### How to read the live visuals

- The **shield** counts distinct detected breaches in this simulated run. An active breakdown or a held lot is a problem being managed. Neither automatically means a rule was broken. Click a breakdown or hold count to open Quality & Maintenance.
- A **health dial** shows condition from 0 to 100. Failure risk is a separate model estimate. Health of 70% does not imply a 30% chance of failure.
- **Connectors** show the state of neighboring stations. Moving green means work, amber means a degraded station, red means stopped or unavailable, and muted gray means idle. Reduced-motion settings keep the connectors still.
- **Timeline** runs left to right from zero to the selected horizon, normally 48 hours. Cyan is production, purple is rerouted production, amber is planned service and red is breakdown time. The white line is the clock. Small labels are order suffixes. Select a block to see the full ID, due time and interval.
- **Auto-Play** requests one simulated hour every second while the browser allows it. Slow responses skip a tick to prevent overlap. Stop Auto-Play stops the timer. Pause blocks manual steps and injections as well. Resume unlocks them. Opening Client Data, signing out, refreshing the tab, reaching the end or a request error stops playback.
- **Live disruptions** affect only the current run. The spike requires a working M2 with no planned service already queued. A rush job adds ten urgent units due four hours later. Supplier delay shifts a selected open delivery by six hours. The agents reassess the plant. A request creates a conflict card only when goals actually compete.

## 5. Workplace terms in easy words

| Term | Easy meaning |
|---|---|
| POC, proof of concept | A working experiment to see whether an idea deserves a bigger trial. |
| Pilot | A small real-world trial with agreed goals and limits. |
| Stakeholder | Someone affected by the decision, such as a plant manager or customer. |
| KPI, key performance indicator | A number that tells us how well something is going. |
| OTIF, on time in full | The share of all entered orders shipped by the deadline with every good unit. Eight of ten means 80%. The live trend uses dispatched orders only. |
| Delta / pp | Delta means change. Moving from 60% to 70% is +10 percentage points, or pp. |
| Baseline | The current method used for comparison. Here it uses fixed rules. |
| FIFO | First in, first out. The oldest eligible job gets the next turn. |
| Slack | Time left after the estimated work. Four hours until due and three hours of work means one hour of slack. |
| Bottleneck / congestion | A slow or busy step that makes other jobs wait. |
| Rerouting / line balancing | Sending compatible waiting work to another line to share the load. |
| Lead time / ETA | How long something takes / when we expect it to arrive. |
| PO / procurement | A purchase order / the work and cost of buying supplies. |
| MRP | Material requirements planning. Work out what the orders need and compare that with available and incoming stock. |
| Reorder level / quantity | The stock level that signals a purchase and the amount normally ordered. |
| Expedite / surcharge | Ask for faster delivery / the extra fee for doing so. |
| Holding cost | The cost of keeping stock on the shelf over time. |
| QA / batch / lot | Quality assurance checks the work. A batch or lot is a group of items tracked together. |
| Scrap / rework | Bad output that costs money / extra work to restore the required quantity. |
| PM / CM | Preventive maintenance services equipment before failure. Corrective maintenance repairs it after failure. |
| Downtime / utilisation | Time machines are unavailable / the share of available calendar machine-hours spent running. Two machines stopped for one hour each add two machine-hours. |
| Throughput / output | Throughput is production per unit of time. Output is the total number of good units in the period. |
| Hard constraint / lockout | A rule the system must enforce / a machine is blocked from work until cleared. |
| Penalty / operating cost | Charge for late delivery / all modeled maintenance, downtime, inspection, scrap, rework, stock, purchasing and late charges combined. |
| Expected cost | Chance multiplied by consequence. A 20% chance of a $1,000 repair gives $200 expected repair cost. |
| ROI, return on investment | Net benefit divided by the cost of the investment. These simulations estimate operating differences. A real ROI needs implementation and running costs. |
| Seed / horizon | A seed repeats the same starting random streams. The horizon is simulated time, for example 48 hours. Repeat the same actions at the same hours to reproduce a disrupted run. |
| Paired trial | Both methods use the same starting conditions and seed. Their decisions can lead to different events. |
| Average / 95% confidence interval | The mean across trials / an uncertainty range for the average difference. An individual shift can fall outside it. |
| p-value | How unusual a difference this large would be under a no-average-difference model. It cannot prove real factory savings. |
| Audit trail / replay | A record of what was suggested, decided and done / reading that record in time order. |
| Telemetry / RPM / torque | Equipment readings / turns per minute / twisting force. The temperature gap is measured in kelvin (K), power in watts (W). |
| API / database / session | How the screen asks the server for information / where saved records live / temporary browser state. |
| CSV / XLSX / code splitting | A text table / a modern Excel file / loading only the app sections the visitor needs. |

For technical details see the [internship guide](PROJECT_EXPLANATION_INTERNSHIP.md) and [architecture](architecture.md).
