# MX1 results · 17 December 2026

[One-page PDF](../output/pdf/MX1-Results.pdf) · [Recorded walkthrough](../output/MX1-demo.mp4) · [All 50 pairs](holdout.json) · [Replay archive](../data/validation/EVAL-3e9719971f794671ab3e7d7615d82666.zip)

**Local agents improved delivery and reduced simulated cost in all 50 held-out pairs.** Every one of the 100 runs recorded zero hard-constraint violations. This measures a synthetic SimPy factory using local decision rules. Claude and deployment were excluded.

## How we scored the test

We froze the [protocol and code hashes](holdout-protocol.json) at commit `c12774f` before scoring. Development used seeds 1–50. The held-out test used seeds 73001–73050 once per controller, with all cases included. Each pair had identical generated plant inputs, initial random seeds and 360 orders over 720 continuous hours. The baseline selects the oldest eligible job first and schedules preventive service every ten runtime hours. SimPy determines actual outcomes. On-time and in-full delivery (OTIF) counts all orders due, including unfinished work. Late penalties include overdue work at cutoff.

| Monthly measure | Fixed rules | Local agents | Agents minus rules | Paired 95% interval |
| --- | ---: | ---: | ---: | ---: |
| OTIF | 18.43% | 58.37% | +39.94 pp | +37.82 to +42.06 pp |
| Total simulated cost | $1,544,745.79 | $859,128.66 | −$685,617.13 | −$709,564 to −$661,670 |
| Downtime in machine-hours | 351.63 | 378.86 | +27.23 | +18.52 to +35.95 |
| Defect rate | 7.27% | 5.50% | −1.78 pp | −1.89 to −1.66 pp |

Each interval is a two-sided Student’s t interval for the mean of 50 paired differences. “pp” means percentage points. The OTIF interval lies above zero and cost lies below zero. All 100 logs passed verification. A second full run reproduced all scores. The intervals reflect variation under this synthetic generator. The test shares the same templates and assumptions as development.

## What failed and why it matters

- **Availability fell.** Agents had more downtime in 40 months. In seed 73044, dispatches were 360 vs 311 and breakdowns were 74 vs 58. The 81.3 extra machine-hours comprised 300.6 vs 222.5 hours of breakdowns and 82.2 vs 79.0 of preventive service. Higher workload could contribute. A matched-workload test would be needed to isolate its effect.
- **41.63% of orders still missed the target.** Late penalties averaged $31,195.75 vs $807,003.42. Removing the fees from those same bills makes agents $90,190.54 more expensive. This accounting check leaves decisions unchanged. Verify contracts and procurement costs before forecasting any saving.
- **Sensor advice can fail.** The separate [AI4I tree](AI4I-Manager-Guide.md) flagged 44 of 61 failures in 2,000 held-out readings with three false alarms. It missed overstrain on row 1420. Product tier is absent from this sensor-only model. The tree has no authority to release a lockout.

## What production would need

Obtain written approval for order histories, supplier performance, sensor and fault logs, actual contract penalties and shift data. Replay a later period in read-only mode using order, production and maintenance systems. Validate safety interlocks and access controls with plant engineers. **₹0 incremental local cost** used existing hardware, free software and synthetic data. A pilot needs estimates for integration, security, storage, monitoring, support and any future model use.
