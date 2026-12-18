# MX1 user guide

MX1 simulates a factory so you can test a production plan, compare costs and investigate delays before changing a shift. All examples use synthetic data.

[Quick start](../README.md#quick-start) · [Screens and controls](#4-screens-and-controls) · [Glossary](#5-glossary) · [Test results](results_note.md)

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
7. **Dispatch and measure.** Dispatch means the order left the factory. Both the time and full quantity count. The dashboard tracks costs, late orders and the decision history.

## 3. Who makes the decisions?

An **agent** is a software specialist. In the default local mode, each follows programmed rules. The [50-month evaluation](validation.md) uses these rules. In [Ollama mode](ollama.md), Qwen3 4B reviews eligible proposals for each role and selects which actions to approve or defer. The separate [AI4I model](ai4i.md) checks sensor readings and provides inspection advice.

| Team | What it asks | What it can do |
|---|---|---|
| Maintenance | Could a machine fail? | Request planned service, emergency repair or lockout. |
| Quality | Could bad parts reach a customer? | Ask for another check, hold a batch or release it after rework. |
| Scheduling | What should run next? | Raise priority, move a waiting job or dispatch a ready order. |
| Materials | Will we run out? | Reserve stock or request a purchase. |
| Coordinator | Which proposals can work together? | Compare alternatives, accept or reject proposals and send approved actions for validation. |

A **proposal** is a suggestion. A **conflict** means two goals compete. A **trade-off** is what you gain and give up. **Validation** is a separate check that an approved action is allowed. A rejection can be a good outcome. Blocking a bad action protects the plant.

## 4. Screens and controls

The built-in demo accounts share one sample plant. A new **Client Sign Up** account has its own workspace with equipment and product definitions, zero stock, no orders, no quality signals and no previous runs. Loading a preset replaces the current workspace inputs.

### Client Data & AI Journey

1. **Enter factory data.** Add orders manually or import a [sample CSV or Excel file](examples). Check the machine settings, stock, product recipes and quality signals. Order imports replace the draft list. Inventory imports update matching materials. Save to apply the changes.
2. **Run pre-flight analysis.** Check material shortages, machine health and workload by line. Choose a name, seed, duration and simulation provider. The initial checks run locally.
3. **Compare results.** Review the selected controller against fixed rules using the same orders. Pin a run and change one input to compare scenarios. Export a printable [summary report](examples/executive-summary.html).

### Dashboards

| Screen | Main controls and data |
| --- | --- |
| Executive Overview | Track completed orders, on-time delivery, costs, machine use, alerts and trends. The provider label identifies the controller for the active run. |
| Digital Twin | Select a machine for health, failure risk, job progress, tool wear, speed, temperature and service history. Cycle time controls processing speed. Capacity is a displayed setting. |
| AI Agent Control Room | Compare cost estimates, specialist proposals, the Coordinator’s choice and the simulator’s validation outcome. Reliability thresholds can override a lower cost estimate. |
| Production Management | Filter by line and select timeline blocks to trace orders, reroutes, downtime and deadlines. Queued orders have no start time until work begins. |
| Inventory & Materials | Review on-hand, reserved and available stock alongside supplier lead times, open purchase orders and holding costs. |
| Quality & Maintenance | Inspect defects, held lots, repair history and staffing by shift. Explore the [AI4I sensor examples](ai4i.md) without changing the factory. |
| Simulation Lab | Select a controller and seed, reset, step through time, inject a disruption, enable Auto-Play or launch a paired benchmark. |
| Performance Comparison | Compare costs, delivery and uncertainty across matched runs. The [held-out evaluation](validation.md) is separate from practice runs. |
| Decision History & Replay | Filter by specialist or outcome. Use the slider, Prev or Next to inspect decisions and time-stamped events. Download archived runs as JSON. |

### How to read the live visuals

- The **shield** counts distinct detected breaches in this simulated run. An active breakdown or a held lot is a problem being managed. Neither automatically means a rule was broken. Click a breakdown or hold count to open Quality & Maintenance.
- A **health dial** shows condition from 0 to 100. Failure risk is a separate model estimate. Health of 70% does not imply a 30% chance of failure.
- **Connectors** show the state of neighboring stations. Moving green means work, amber means a degraded station, red means stopped or unavailable, and muted gray means idle. Reduced-motion settings keep the connectors still.
- **Timeline** runs left to right from zero to the selected horizon, normally 48 hours. Cyan is production, purple is rerouted production, amber is planned service and red is breakdown time. The white line is the clock. Small labels are order suffixes. Select a block to see the full ID, due time and interval.
- **Auto-Play** requests one simulated hour every second while the browser allows it. Slow responses skip a tick to prevent overlap. Stop Auto-Play stops the timer. Pause blocks manual steps and injections as well. Resume unlocks them. Opening Client Data, signing out, refreshing the tab, reaching the end or a request error stops playback.
- **Live disruptions** affect only the current run. The spike requires a working M2 with no planned service already queued. A rush job adds ten urgent units due four hours later. Supplier delay shifts a selected open delivery by six hours. The agents reassess the plant. A request creates a conflict card only when goals actually compete.

## 5. Glossary

| Term | Easy meaning |
|---|---|
| POC, proof of concept | A working experiment to see whether an idea deserves a bigger trial. |
| Pilot | A small real-world trial with agreed goals and limits. |
| Stakeholder | Someone affected by a decision, such as a customer or machine operator. |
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

See [architecture and API](architecture.md) for implementation details and [verification](testing.md) for test coverage.
