# MX1 measured results · 16 December 2026

> **Monthly verification** · See the [30-day benchmark, all 100 saved runs and replay instructions](monthly.md). The original 48-hour quick demonstration retains its own results. Select the matching duration before presenting figures.

## What we ran

The [benchmark data](benchmark.json) contains every paired result. Each of seeds 1–50 ran for 48 simulated hours with the bundled synthetic factory. The comparison uses programmed local agents and the FIFO baseline. No injected shocks, customer imports or Claude calls were part of this benchmark.

| Metric | Local agents | Fixed rules | Mean paired difference | 95% interval for difference |
|---|---:|---:|---:|---:|
| On time and in full | 61.17% | 46.58% | +14.58 pp | +9.73 to +19.43 pp |
| Operating cost | $44,415.55 | $55,714.29 | −$11,298.75 | −$13,127.77 to −$9,469.73 |
| Defect rate | 5.50% | 8.49% | −2.99 pp | −3.38 to −2.60 pp |
| Good units | 476.4 | 402.5 | +73.9 | Not calculated |
| Machine downtime | 25.96h | 23.60h | +2.36h | +0.64h to +4.08h |
| Recorded breaches across trials | 0 | 0 | 0 | Not applicable |

The differences are local agents minus fixed rules, calculated before rounding the two displayed means. The paired Student t-test gives p < 0.0001 for delivery, cost and defects, and p = 0.008341 for downtime. The stored zero p-values are rounded. Local agents achieved higher OTIF in 40 of 50 pairs and lower cost in 47 of 50 pairs.

## Where the money changed

Average purchasing fell by $7,978.08 and late fees by $4,550.87. Scrap and rework fell by $754.44 and holding costs by $171.97. Average service spending increased by $436.76, downtime cost by $952.65 and inspection cost by $767.20. The model counts both planned and unplanned stops. A reduction in total downtime cannot be claimed.

At 48 hours the model charges purchases when placed, books maintenance and downtime at repair completion, and does not credit remaining material as an asset. It charges an overdue unfinished order at least one late hour plus $12 per requested unit. Procurement differences can reflect the timing of purchases. Do not annualize this result without validating costs and closing inventory.

## Single-run examples for a presentation

Use the full preset, seed 42 and 48h. Each row below is a fresh client comparison with no disruptions. The [demo script](demo_script.md) specifies the order of imports.

| Scenario | OTIF agents / rules | Agents | Fixed rules | Savings under agents |
|---|---|---:|---:|---:|
| Full 24 orders | 83.33% / 45.83% | $39,139.88 | $58,167.44 | $19,027.56 |
| Three example orders with default stock | 66.67% / 66.67% | $6,604.56 | $6,572.41 | −$32.15 |
| Same three orders with 10 coils | 100.00% / 66.67% | $8,256.56 | $9,041.51 | $784.95 |

Open the [full plant executive report](examples/executive-summary.html) exported from Step 3. Its $19,027.56 saving applies to seed 42 only.

Changing stock changes the work sequence and which events consume random draws. A better outcome on one stressed run does not establish that a shortage improves delivery. The single-run table and the 50-pair benchmark answer different questions.

## Interpretation limits

The engine draws on AI4I failure concepts and synthetic starting conditions. The audit checks model states at simulation steps and KPI reads. These measurements cannot certify a physical plant. Rollout would require validated machine and order feeds, real cost calibration, independent control review, per-customer data isolation, production authentication and a human-approved pilot. The local result does not measure a live language model.
