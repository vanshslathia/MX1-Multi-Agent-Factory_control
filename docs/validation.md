# Reproduce the MX1 test

[One-page brief](../output/pdf/MX1-Results.pdf) · [Full scores](holdout.json) · [Frozen protocol](holdout-protocol.json) · [All inputs and replays](../data/validation/EVAL-3e9719971f794671ab3e7d7615d82666.zip)

## Scope

The target was higher on-time and in-full delivery (OTIF), lower total cost, no hard-constraint violations and a decision log for each run. SimPy supplies the outcomes. The policy and generator were frozen in commit `c12774f` before scoring. These results establish performance of local policies in the synthetic plant only. They do not measure Claude or a client's operations.

| Use | Seeds | Inputs |
| --- | --- | --- |
| Interactive example | 42 | Full synthetic 24-order preset, 48 hours |
| Practice benchmark | 1–50 | Fixed reference or generated light, standard and stress profiles |
| Published test | 73001–73050 | Generated standard profile, 720 hours, 360 orders per seed |

Both controllers start from independent copies of the same plant and seeds. Orders, stock, machine condition, selected recipe quantities, staffing and supplier times vary by seed. Shifts and prices are simulated inputs. Different actions can consume random draws at different times. This is a paired comparison of starting conditions, without forcing identical breakdowns. Both methods carry their own queues, wear, stocks and purchases across the entire month. Agents have a 24-hour planning window. The oldest-eligible-order baseline uses periodic service and reactive rules. We compare whole policies, so the score cannot isolate one individual feature.

## Generate a plant locally

After [setup](../README.md#quick-start), run these from the repository root in PowerShell. Each export protects existing files. Use a fresh output name on repeat.

```powershell
.\backend\.venv\Scripts\python.exe backend\generate_plant.py --seed 42 --hours 720 --difficulty standard --out plant-42.json
.\backend\.venv\Scripts\python.exe backend\generate_plant.py --seed 42 --hours 720 --difficulty stress --out plant-42-stress.json
```

| Generated profile | Batch quantities | Starting stock | Starting wear adjustment |
| --- | ---: | ---: | ---: |
| Light | ×0.8 | ×1.2 | −12 min |
| Standard | ×1.0 | ×1.0 | 0 min |
| Stress | ×1.2 | ×0.8 | +20 min |

The same seed retains the underlying random variation. Quantities are rounded and wear is bounded below by zero. All generated files are labeled synthetic. [Data sources and licence](../data/dataset_licences.md)

## Run and audit the scores

```powershell
.\backend\.venv\Scripts\python.exe backend\verify_monthly.py data\validation\EVAL-3e9719971f794671ab3e7d7615d82666.zip
.\backend\.venv\Scripts\python.exe backend\reproduce_holdout.py
```

The first command audits the supplied archive offline. The second extracts the original local-policy code from the frozen Git revision into a temporary directory, verifies the protocol hashes, simulates 50 pairs and checks the resulting ZIP in `output/holdout/`. Use a full Git clone, the pinned requirements and a standard Python interpreter with assertions enabled. The old run_holdout.py intentionally refuses changed controller code. The new wrapper runs that same verifier against the exact pre-Ollama sources. [Qwen has its own separate synthetic example](ollama.md). The suite checks generated inputs, arrivals, clocks, totals, closing reservations, non-overlapping machine blocks, constraint records, agent proposals matched to decisions and recomputed intervals. An agent action rejected by validation differs from an executed constraint breach.

All 50 pairs are included. The predeclared pass rule requires the lower bound of the OTIF difference above zero and the upper bound of the cost difference below zero, zero hard violations and 100 verified episodes. One seed contributes one paired difference. A reported mean uses all 50. Each 95% interval is the mean plus or minus the two-sided Student’s t critical value at 49 degrees of freedom times the sample standard deviation divided by √50. Tiny p-values are rounded in JSON.

The independent repeat matched every summary, input hash and pair after ignoring the new evaluation identifier and completion timestamp. The archived synthetic months are now visible. Further policy tuning needs **fresh reserved seeds** and a new frozen specification before the next score.

## Inspect an individual decision

1. Sign in and choose **Performance Comparison → Held-out test · 50 months**. The top header follows the separate interactive clock. Read the benchmark’s own seed range and violations badge.
2. **Inspect agents** opens seed 73044, the largest downtime loss. Step forward with **Next**. Review the proposed tool action, reason, validation and execution. Choose **Download full replay** for the complete JSON.
3. In **Replay run**, choose the FIFO record for seed 73044 in the held-out group. Fixed rules record decisions directly. For other seeds use the two links in each comparison row.
4. The ZIP contains `report.json`, template files, generated plants and orders in `inputs/`, and one JSON episode per controller per seed. Group `machine_intervals` by kind and sum end minus start, using hour 720 for an open interval. See the [loss analysis](results_note.md).
5. To practice a new scenario, choose **Simulation Lab → Benchmark duration → Synthetic plant difficulty → Launch 50**. This uses generated or fixed synthetic data, independent of private client orders. Practice results cannot overwrite the supplied test.
