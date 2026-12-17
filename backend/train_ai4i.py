"""Rebuild the offline tree and its held-out evidence with python backend/train_ai4i.py."""
import csv
import hashlib
import json
from pathlib import Path

import numpy as np
import sklearn
from sklearn.tree import DecisionTreeClassifier

from app.services.ai4i import MODEL_PATH, SENSORS, classify, features

CSV_PATH = MODEL_PATH.with_name("ai4i2020.csv")
SHA256 = "dc6630cd9b1f0f853922fad78a1b6436570d3f1ec863f1dd5c4340ac56bc8a8e"
COLUMNS = ["Air temperature [K]", "Process temperature [K]", "Rotational speed [rpm]",
           "Torque [Nm]", "Tool wear [min]"]
MODES = ["TWF", "HDF", "PWF", "OSF", "RNF"]


def export_tree(tree, keys, index=0):
    if tree.children_left[index] == -1:
        n = int(tree.n_node_samples[index])
        return {"rows": n, "failures": round(float(tree.value[index, 0, 1]) * n)}
    return {
        "feature": keys[tree.feature[index]],
        "threshold": float(tree.threshold[index]),
        "left": export_tree(tree, keys, tree.children_left[index]),
        "right": export_tree(tree, keys, tree.children_right[index]),
    }


def metrics(truth, flagged):
    tp = int((truth & flagged).sum())
    fp = int((~truth & flagged).sum())
    fn = int((truth & ~flagged).sum())
    tn = int((~truth & ~flagged).sum())
    return {
        "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "precision": round(tp / max(tp + fp, 1), 5),
        "recall": round(tp / max(tp + fn, 1), 5),
        "f1": round(2 * tp / max(2 * tp + fp + fn, 1), 5),
    }


def train(path: Path):
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != SHA256:
        raise ValueError("Expected the original UCI AI4I 2020 ZIP member. Check source and line endings.")
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    assert [int(r["UDI"]) for r in rows] == list(range(1, 10001))
    readings = [dict(zip(SENSORS, (float(r[c]) for c in COLUMNS))) for r in rows]
    keys = list(features(readings[0]))
    x = np.array([list(features(r).values()) for r in readings])
    y = np.array([int(row["Machine failure"]) for row in rows], dtype=bool)
    assert np.isfinite(x).all()
    # Reserve every fifth contiguous block of 100. No tuning on the test blocks.
    test = np.arange(len(rows)) // 100 % 5 == 4
    train_x = x[~test]
    options = dict(max_depth=7, min_samples_leaf=8, random_state=42)
    clf = DecisionTreeClassifier(**options).fit(train_x, y[~test])
    data = {
        "tree": export_tree(clf.tree_, keys),
        "ranges": {key: [float(col.min()), float(col.max())] for key, col in zip(keys, train_x.T)},
    }
    checks = [classify(r, data) for r in readings]
    raw = np.array([c["failures"] * 2 > c["samples"] for c in checks])
    np.testing.assert_array_equal(raw, clf.predict(x))
    flagged = np.array([c["status"] == "review" for c in checks])
    outside = np.array([c["status"] == "outside" for c in checks])
    data["report"] = {
        "dataset": "UCI AI4I 2020", "doi": "10.24432/C5HS5C", "sha256": digest,
        "model": "Decision tree", "sklearn": sklearn.__version__, "options": options,
        "target": "Machine failure", "features": keys,
        "rows": len(rows), "failures": int(y.sum()), "train": len(train_x),
        "test": int(test.sum()), "test_failures": int(y[test].sum()),
        "split": "Every fifth block of 100 rows in original file order was held out.",
        "mode_counts": {m: sum(int(r[m]) for r in rows) for m in MODES},
        "inconsistent_mode_rows": sum(any(int(r[m]) for m in MODES) != bool(label)
                                      for r, label in zip(rows, y)),
        "raw_tree": metrics(y[test], raw[test]),
        # Unsupported cases still count in the recall denominator.
        "screen": metrics(y[test], flagged[test]),
        "outside": int(outside[test].sum()), "outside_failures": int(y[test & outside].sum()),
    }
    examples = {}
    for i in np.flatnonzero(test & ~outside):
        key = ("detected" if y[i] else "false_alarm") if flagged[i] else ("missed" if y[i] else "normal")
        if key not in examples:
            examples[key] = {"udi": int(rows[i]["UDI"]), "reading": readings[i],
                             "failure": bool(y[i]), "modes": [m for m in MODES if int(rows[i][m])]}
    data["examples"] = examples
    return data


if __name__ == "__main__":
    result = train(CSV_PATH)
    MODEL_PATH.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(result["report"], indent=2))
    print(json.dumps(result["examples"], indent=2))
