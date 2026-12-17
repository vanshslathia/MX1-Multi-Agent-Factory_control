# MX1 monthly experiment and replay

> **Current evidence** · Use the [five-minute script](manager-demo.md) and [held-out results](results_note.md) for the final presentation. Any earlier 48-hour examples and seeds 1–50 below are practice material.

This is the 30-day verification protocol. Keep the original 48-hour experiment for the short demonstration. Both experiments use the same simulated factory. These measurements used local policies only.

## Show the finished result

1. Open the [local demo](http://127.0.0.1:8010), choose Client Journey and sign in. If needed, see [startup instructions](../README.md).
2. Open **Performance Comparison**. Choose **30 days · 720h** in **Saved benchmark**. The reference archive begins with **320291**. The header always refers to the separate interactive plant.
3. In **Paired runs & replay** choose a seed. Click **Agents**. Examine the observation, proposal, reason, decision, validation and outcome. Use Next, Prev or the time-ordered slider. The filters narrow the list. **Show in replay** jumps to the corresponding decision.
4. Click **Download full replay (JSON)** to keep this run. For comparison, open the same seed's **FIFO** entry in the Replay run dropdown. FIFO entries show controller rules and results. They do not have specialist proposals.
5. To repeat the experiment open **Simulation Lab**, choose **AI Multi-Agent (Policy Fallback)** and set **Benchmark duration** to **Full month · 720h · 360 orders**. Click **Launch 50-Seed Paired Evaluation** and wait for 50 / 50 and completed. This leaves interactive orders, client imports and live shocks alone. A new archive is created on every successful evaluation.

![Monthly evaluation controls](screenshots/monthlyLab.png)

![Saved comparison and paired rows](screenshots/monthlyResults.png)

![Replay of the agent method at seed 50](screenshots/monthlyReplay.png)

## What to say

“Each method ran 50 full simulated months. In every pair we gave both methods the same demand and starting conditions. The agents delivered 59.25% of orders on time and in full compared with 16.88% under fixed rules. Modeled cost was 45.14% lower. Most of that difference is the cost of missed deadlines. We also used 27.29 more machine-hours of downtime. I would validate our real backlog, penalty rates and spare capacity before using this estimate in a budget.”

## Results from seeds 1–50

| Measure | Agents | Fixed rules | Agents minus rules | 95% paired interval |
|---|---:|---:|---:|---:|
| On time and in full | 59.25% | 16.88% | +42.367 pp | +40.088 to +44.645 pp |
| Operating cost per month | $852,892.86 | $1,554,636.22 | −$701,743.36 | −$727,167.86 to −$676,318.86 |
| Mean dispatched orders out of 360 | 359.34 | 306.94 | +52.40 | — |
| Good units | 7,264.1 | 6,221.2 | +1,042.9 | — |
| Defect rate | 5.53% | 7.30% | −1.770 pp | −1.873 to −1.668 pp |
| Machine downtime | 375.50h | 348.22h | +27.288h | +20.531 to +34.044h |

The local agents won on both OTIF and cost in **50 of 50 pairs**. All 100 runs completed, totaling 72,000 simulated hours. The simulator recorded zero hard constraint breaches. The experiment includes 117,461 agent decisions, 10,272 fixed-rule controller decisions, 1,828 conflicts and 188,714 events. The [summary and every pair](monthly-benchmark.json) and [complete replay ZIP](../output/benchmarks/EVAL-32029161bb3d4669a6e83c204100810c.zip) are available for inspection.

The monthly delivery interval uses unrounded order counts. Paired Student t intervals estimate the average across these synthetic seeds. A displayed zero p-value in JSON is rounded. Only machine, quality, supplier and demand randomness vary. Other assumptions, including the order mix, factory capacity and prices, are shared.

**Interpretation.** Late charges averaged $819,520.25 with FIFO and $28,675.52 with agents. Fixed rules accumulated a backlog. Without late charges, the agent method cost roughly $89,101 more per month. The baseline and agents also differ in quality, maintenance and procurement policies. This measures the combined policies. It does not isolate the effect of any one specialist. Neither the confidence intervals nor the zero recorded breaches establish real-world performance.

## Repeat and audit

Run these commands in PowerShell from the project root.

~~~powershell
.\backend\.venv\Scripts\python.exe backend\run_monthly.py
.\backend\.venv\Scripts\python.exe backend\verify_monthly.py output\benchmarks\EVAL-32029161bb3d4669a6e83c204100810c.zip
~~~

The first command creates a new JSON report and ZIP with a unique ID. To audit the new experiment, pass its printed ZIP path to the second command. Verification reads every episode, checks input hashes and arrival schedules, pairs decisions with their proposals, checks closing stock and machine intervals, and checks the reported intervals against raw counts and costs.

Every ZIP contains report.json, the synthetic source files, the 50 generated order books and a JSON record per method and seed. A record includes KPIs, decision timeline, proposals when applicable, events, machine intervals, closing stock and any recorded breaches. The system publishes the ZIP only after the full experiment finishes. Keep the ZIP to keep replay available.

The demo reads output/benchmarks. Other SQLite servers keep an archive directory beside their database by default. Set BENCHMARK_DIR to override this. The authenticated API exposes GET /api/simulation/benchmarks, GET /api/simulation/results?evaluation_id=... and GET /api/simulation/{run_id}/replay. Saved benchmark IDs are separate from the 30 most recent interactive runs. The complete replay for the old 48-hour reference cannot be recovered from a summary alone. Run the quick experiment again to create those logs.

See the [dataset origin and generation method](../data/dataset_licences.md) for the precise order generator and caveats.
