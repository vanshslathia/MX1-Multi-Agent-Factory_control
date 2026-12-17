# How MX1 uses AI4I 2020

## Say this to Ashish

> Ashish, I used the UCI dataset you shared in two ways. Its failure descriptions helped us model how machines can break down in the simulator. I also trained a decision tree on 8,000 sensor readings and kept 2,000 separate to test it. The website can show what triggered an inspection alert. It caught 44 of the 61 recorded failures in that test and raised three false alarms. I use it as a second check because it can miss failures. The simulator keeps its own safety and maintenance rules.

The [UCI AI4I 2020 dataset](https://archive.ics.uci.edu/dataset/601/ai4i+2020+predictive+maintenance+dataset) is synthetic. It describes whether failure occurred with a set of readings. It gives no countdown to breakdown. A successful check at one moment cannot establish that a machine is safe to run for the next shift.

## Show this in 90 seconds

No order, simulation or paid AI account is required. Leave any unsaved order form open. If the application was updated while you were working, open a new tab at the same address.

1. Open **Client Data & AI Journey → Machines & Health**. Scroll below the five machines to **AI4I maintenance check**. The top table is the factory draft. The panel below is for experiments.
2. Click **Normal reading**. Say “This is row 401 from the test set. The dataset shows no failure, and the model gives no alert.”
3. Click **Detected failure**. Point to **UCI row 443** and **Recorded · Failure · Power**. Say “These readings came from the test set. The model received only the sensor values. We can compare its answer with the outcome recorded by UCI.”
4. Open **How the tree decided**. Say “At 1,399 revolutions per minute and 61.5 newton-metres of torque, calculated power is about 9,010 watts. That exceeds the 9,005-watt split the model learned for this branch. All 40 training examples in this branch were marked as failures.” A branch is a group that passed the same checks. The count describes past examples, without guaranteeing the next outcome.
5. In the lower check panel only, change **Torque** to **45**. Keep speed unchanged. The model now shows **No model alert**. Say “We changed one input to see how the model responds. There is no recorded result for this hypothetical reading.” This is a demonstration of model behavior, not an operating recommendation.
6. Click **Missed failure**. Row 1420 has an overstrain failure but receives no model alert. Say “The model missed this one. That is why an alert is only one part of our review.” Click **False alarm** to show the reverse error on row 5989.
7. Choose **Back to M2**. The original values return. Verify the order count and clock have not changed. Continue entering customer orders.
8. Later, after saving orders, see the five checks in **AI Pre-Flight Analysis**. During simulation, open **Quality & Maintenance** for current readings or select a machine in **Digital Twin** for a branch explanation. The simulator risk percentage uses MX1’s separate formula. The classifier never changes lockouts, maintenance schedules, health, inventory, production orders or the simulation clock.

![The AI4I check identifies a power failure on row 443 and explains its decision](screenshots/ai4i-evidence.png)

## What the terms mean

| Term | Meaning in this demo |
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

The table counts the 16 out-of-range rows separately. The website includes all 61 failures in the recall denominator. Before the range check, the raw tree flagged 47 failures and 3 false alarms. Always use the website figures when explaining what managers actually see.

The normal app loads the JSON locally. To reproduce training on Windows, from the project root run the following commands with the existing Python 3.12 environment.

```powershell
.\backend\.venv\Scripts\python.exe -m pip install -r backend\requirements-training.txt
.\backend\.venv\Scripts\python.exe backend\train_ai4i.py
.\backend\.venv\Scripts\python.exe -m pytest backend\tests\test_ai4i.py -q
```

Restart the backend after replacing the loaded model. The training script only reads the UCI CSV. It does not train on client inputs. The supplemental [source and licence notes](../data/dataset_licences.md) document the simulator adaptations.

**Attribution.** AI4I 2020 Predictive Maintenance Dataset, Stephan Matzka (2020), [UCI Machine Learning Repository](https://doi.org/10.24432/C5HS5C), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The fitted tree, derived features, examples and evaluation are MX1 adaptations.
