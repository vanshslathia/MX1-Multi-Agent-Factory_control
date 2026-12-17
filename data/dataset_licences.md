# External Dataset Sources & Licences

## 1. AI4I 2020 Predictive Maintenance Dataset (Training and simulator reference data)

- **Dataset Name:** AI4I 2020 Predictive Maintenance Dataset
- **Source:** UCI Machine Learning Repository (Dataset ID: 601) — https://archive.ics.uci.edu/dataset/601/ai4i+2020+predictive+maintenance+dataset
- **Creator / Attribution:** Stephan Matzka, School of Engineering - Technology and Life, Hochschule für Technik und Wirtschaft (HTW) Berlin, Germany (2020).
- **Verified Licence:** **Creative Commons Attribution 4.0 International (CC BY 4.0)**
  - Licence URL: https://creativecommons.org/licenses/by/4.0/
  - Permissions: Share (copy and redistribute in any medium or format) and Adapt (remix, transform, and build upon for any purpose), provided appropriate credit is given, a link to the licence is provided, and any changes made are indicated.
- **Training file** · [ai4i2020.csv](external/ai4i2020.csv) is the unchanged CSV from the [UCI archive](https://archive.ics.uci.edu/static/public/601/ai4i+2020+predictive+maintenance+dataset.zip), [DOI 10.24432/C5HS5C](https://doi.org/10.24432/C5HS5C). MX1 derives a decision tree, physical features, a test report and four examples. The tree classifies current conditions independently of the simulator. [Training, data checks, results and limitations](../docs/AI4I-Manager-Guide.md).
- **How Used in MX1:**
  - MX1 models machine degradation and breakdown dynamics using the five documented failure modes and physical feature relationships from AI4I 2020:
    1. **TWF (Tool Wear Failure):** Tool wear reaching 200–240 minutes threshold.
    2. **HDF (Heat Dissipation Failure):** Process-to-air temperature differential `< 8.6 K` combined with rotational speed `< 1380 rpm`.
    3. **PWF (Power Failure):** Mechanical power `torque * omega` outside `[3500 W, 9000 W]`.
    4. **OSF (Overstrain Failure):** `tool_wear * torque` exceeding quality-tier limits (`11,000` for L, `12,000` for M, `13,000` for H).
    5. **RNF (Random Failure):** Independent baseline random process failure (`0.1%` per cycle).
  - Changes / Adaptation for MX1: Scaled into continuous discrete-event SimPy machine cycles across 5 factory machines (M1–M5), linking tool wear, thermal stress, and degradation directly to health scores, breakdown risk, and defect probabilities.

---

## 2. Synthetic Datasets Generated for MX1

All factory operational records in `data/synthetic/` are **100% synthetic** and created specifically for this POC:

- `data/synthetic/machines_config.json` — **SYNTHETIC**: 2 production lines, 5 machines (M1–M5), initial health/wear states, processing rates, and cost parameters.
- `data/synthetic/products_bom.json` — **SYNTHETIC**: 4 industrial product families, routing sequences, quality grades, and Bills of Materials (BOM).
- `data/synthetic/materials_suppliers.json` — **SYNTHETIC**: 6 raw materials, stock levels, reorder thresholds, supplier lead times, and unit costs.
- `data/synthetic/employee_rosters.json` — **SYNTHETIC**: 3-shift roster of machine operators, maintenance technicians, and QA inspectors.
- `data/synthetic/orders.json` — **SYNTHETIC**: 24 production orders with varying priorities, quantities, arrival times, and delivery due dates.

## 3. Origin of the operating data and monthly workload

The five factory JSON files are project-provided synthetic fixtures. The original authoring tool, prompts and model records are unavailable. Claude authorship is unverified. The reference practice profile keeps the sample BOMs and rosters fixed. The held-out test regenerates both from these templates. No external API or customer dataset is used to generate monthly demand.

[monthly.py](../backend/app/evaluation/monthly.py) builds a new order book locally using NumPy PCG64 with seed × 1009 + 53. The simulator uses independent streams for machines (+11), quality (+23) and supply (+37). The paired controllers receive the same 360 order records. Fifteen consecutive 48-hour windows each reuse the 24 templates. Each order varies by −2 to +2 units and by up to 30 minutes in 15-minute steps. An arrival cannot move before the start of its window. The same shift moves its deadline to preserve its allowance. Every order receives a unique window prefix.

The simulator runs continuously for 720 hours. Wear, work queues, inventory and outstanding purchases carry across windows. Shifts repeat every 24 hours. Local agents can plan purchases and work using a rolling 24-hour order forecast. All 360 orders count toward the monthly OTIF denominator, including missed orders. The archive stores the original fixture bytes, their SHA-256 hashes, the generated demand for each seed and its canonical digest. The [practice protocol](../docs/monthly.md) documents the earlier reference profile.

## 4. Generated plants and test archives

[synthetic.py](../backend/app/evaluation/synthetic.py) uses a separate PCG64 stream (seed × 1009 + 71) for wear, starting health, torque, stock, supplier lead times, metal quantities in the recipes and shift staffing. Each generated plant carries a synthetic label. [Regenerate the scenarios](../docs/validation.md) without a database or an external service.

**Rights and scope.** The factory templates, generated operating records and replay ZIPs are project-created synthetic material. No separate third-party dataset licence applies to those fixtures. No separate reuse licence for them has been granted here. The UCI data retains its CC BY 4.0 licence and attribution above. The demonstration uses synthetic inputs only. Any real customer records require written authorization.
