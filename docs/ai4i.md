# AI4I 2020 maintenance model

MX1 uses the [UCI AI4I 2020 dataset](https://archive.ics.uci.edu/dataset/601/ai4i+2020+predictive+maintenance+dataset) in two independent ways. The simulator adapts the [five documented failure mechanisms](../data/dataset_licences.md). A decision tree trained on 8,000 synthetic readings separately checks whether current sensor values resemble a recorded failure. On 2,000 held-out readings the tree and range check flagged 44 of 61 failures and raised three false alarms.

The dataset pairs each reading with a failure label. It contains no countdown to a breakdown. The sensor check provides inspection advice only. It cannot clear a lockout, change a maintenance schedule or guarantee safety for a future shift.

## Sensor examples

Open **Client Data & AI Journey → Machines & Health → AI4I maintenance check** or **Quality & Maintenance**. The example panel works independently of the order form, running equipment and simulation clock. Select **How the tree decided** to inspect the comparisons on the selected path.

| Example | UCI row | Recorded outcome | Model response |
| --- | ---: | --- | --- |
| Normal reading | 401 | No failure | No alert |
| Detected failure | 443 | Power failure | Inspection alert |
| Missed failure | 1420 | Overstrain failure | No alert |
| False alarm | 5989 | No failure | Inspection alert |

At row 443, a speed of 1,399 RPM and torque of 61.5 Nm give approximately 9,010 watts. That exceeds the 9,005-watt threshold on this branch. All 40 training readings that reached the same leaf carried a failure label.

Changing torque to 45 Nm at the same speed clears the alert in the example panel. This is a hypothetical input with no recorded outcome. **Back to M2** restores the original values. The simulator uses a separate formula for its machine risk percentage.

![The AI4I check identifies a power failure on row 443 and explains its decision](screenshots/ai4i-evidence.png)

## What the terms mean

| Term | Meaning in MX1 |
| --- | --- |
| Training | Learning which sensor comparisons separate examples with and without failures. |
| Decision tree | A sequence of yes-or-no questions learned from examples. The split points come from training data. |
| Feature | A measurement or a quantity calculated from measurements. |
| Target | The answer the model learns to classify, the CSV column called Machine failure. |
| Test set | Rows kept out of training to check how the model handles unseen examples. |
| Inference | Sending a new set of readings through the trained tree. This happens locally in Python. |
| Precision | Of 47 alerts, 44 were correct. That is 93.6%. |
| Recall | Of 61 recorded failures, 44 triggered an alert. That is 72.1%. |
| False alarm | The model flags a row with no recorded failure. This happened three times. |
| Missed failure | A recorded failure did not get a failure alert. This happened 17 times, including three outside the training ranges. |
| Outside training range | At least one reading or calculated value is beyond what the model saw in training. MX1 asks for verification and withholds the model verdict. |
| RPM | Revolutions per minute, a measure of how fast something spins. |
| Torque | Turning force measured in newton-metres. |
| Tool wear | Accumulated use of the tool in minutes. |
| Temperature gap | Process temperature minus air temperature, both measured in kelvin. |
| Power | Mechanical power in watts, calculated as torque × RPM × π ÷ 30. |

## Reproduce the result

The raw [CSV](../data/external/ai4i2020.csv) is the unmodified member of the [official UCI ZIP](https://archive.ics.uci.edu/static/public/601/ai4i+2020+predictive+maintenance+dataset.zip). Its SHA-256 is `dc6630cd9b1f0f853922fad78a1b6436570d3f1ec863f1dd5c4340ac56bc8a8e`. The [training script](../backend/train_ai4i.py) verifies the file before training.

- **Labels.** Of 10,000 rows, 339 record a failure. We use the original binary target. On 27 rows, that label disagrees with the combined five failure-mode flags. We keep those rows and never use the flags as inputs. A displayed failure type comes from the recorded example, not a prediction of the failure type.
- **Inputs.** Use air temperature, process temperature, rotation speed, torque and tool wear, plus temperature gap, mechanical power and wear × torque. Exclude row ID, product ID and all outcome columns. Product type is omitted because idle machines do not have a current product. The model may miss product-specific overstrain.
- **Split.** In original file order, hold out the last 100 rows in each consecutive group of 500. This checks classification across the file. Some neighboring readings can be correlated. It does not test forecasting future periods or generalization to a new plant.
- **Fit.** A scikit-learn 1.6.1 decision tree uses Gini impurity, maximum depth 7, at least 8 samples per leaf and seed 42. The test rows never enter training or the min/max calculation. The local [JSON model](../data/external/ai4i_tree.json) includes the tree, training ranges, test counts and the first in-range example of each outcome. Export verifies the same tree classifications as scikit-learn on all 10,000 rows.
- **Decision.** A strict majority of failure labels in the leaf produces an alert. If a feature falls outside the training ranges, the website instead asks for manual review. This simple range check cannot detect every unusual combination.
- **Scope.** The model is advisory. The previously published cost and delivery results belong to the simulator experiments. They cannot be attributed to this new classifier. Claude was not trained or invoked for the classifier.

| Result on the 2,000 test rows | Count |
| --- | ---: |
| Failure alert, failure recorded | 44 |
| Failure alert, no failure recorded | 3 |
| No alert, failure recorded | 14 |
| No alert, no failure recorded | 1,923 |
| Outside range, failure recorded | 3 |
| Outside range, no failure recorded | 13 |

The table counts the 16 out-of-range rows separately. The website includes all 61 failures in the recall denominator. Before the range check, the raw tree flagged 47 failures and 3 false alarms. The displayed precision and recall include the range check.

The normal app loads the JSON locally. To reproduce training on Windows, from the project root run the following commands with the existing Python 3.12 environment.

```powershell
.\backend\.venv\Scripts\python.exe -m pip install -r backend\requirements-training.txt
.\backend\.venv\Scripts\python.exe backend\train_ai4i.py
.\backend\.venv\Scripts\python.exe -m pytest backend\tests\test_ai4i.py -q
```

Restart the backend after replacing the loaded model. The training script only reads the UCI CSV. It does not train on client inputs. The supplemental [source and licence notes](../data/dataset_licences.md) document the simulator adaptations.

**Attribution.** AI4I 2020 Predictive Maintenance Dataset, Stephan Matzka (2020), [UCI Machine Learning Repository](https://doi.org/10.24432/C5HS5C), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The fitted tree, derived features, examples and evaluation are MX1 adaptations.
