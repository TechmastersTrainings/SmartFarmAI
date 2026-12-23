"""Train and evaluate SVM, KNN, and Logistic Regression baselines on the same dataset split."""

import csv
import json
import time
from pathlib import Path

import numpy as np
from PIL import Image
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC


SEED = 42
FEATURE_SIZE = (64, 64)
DATASET_DIR = Path("dataset_v2")
SPLIT_CSV = Path("reports/dataset_v2_split.csv")
REPORTS_DIR = Path("reports")


def load_features(split_csv: Path):
    data = {"train": ([], []), "val": ([], []), "test": ([], [])}
    with open(split_csv, newline="") as f:
        for row in csv.DictReader(f):
            img_path = DATASET_DIR / row["rel_path"]
            with Image.open(img_path) as img:
                arr = np.asarray(img.convert("RGB").resize(FEATURE_SIZE), dtype=np.float32) / 255.0
            data[row["split"]][0].append(arr.flatten())
            data[row["split"]][1].append(int(row["label"]))
    return {
        k: (np.vstack(xs), np.array(ys, dtype=np.int32))
        for k, (xs, ys) in data.items()
    }


def main() -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    splits = load_features(SPLIT_CSV)
    X_train, y_train = splits["train"]
    X_val, y_val = splits["val"]
    X_test, y_test = splits["test"]

    models = {
        "SVM (RBF)": make_pipeline(StandardScaler(), SVC(kernel="rbf", C=1.0, random_state=SEED)),
        "KNN (k=5)": make_pipeline(StandardScaler(), KNeighborsClassifier(n_neighbors=5)),
        "Logistic Regression": make_pipeline(
            StandardScaler(), LogisticRegression(max_iter=1000, random_state=SEED)
        ),
    }

    results = []
    for name, clf in models.items():
        t0 = time.perf_counter()
        clf.fit(X_train, y_train)
        train_sec = time.perf_counter() - t0

        train_acc = float(accuracy_score(y_train, clf.predict(X_train)))
        val_acc = float(accuracy_score(y_val, clf.predict(X_val)))

        t1 = time.perf_counter()
        y_pred = clf.predict(X_test)
        infer_ms = ((time.perf_counter() - t1) / len(X_test)) * 1000.0

        results.append({
            "model": name,
            "feature_representation": f"{FEATURE_SIZE[0]}x{FEATURE_SIZE[1]}x3 flattened + StandardScaler",
            "train_accuracy": round(train_acc, 4),
            "val_accuracy": round(val_acc, 4),
            "test_accuracy": round(float(accuracy_score(y_test, y_pred)), 4),
            "test_precision": round(float(precision_score(y_test, y_pred, zero_division=0)), 4),
            "test_recall": round(float(recall_score(y_test, y_pred, zero_division=0)), 4),
            "test_f1_score": round(float(f1_score(y_test, y_pred, zero_division=0)), 4),
            "training_duration_seconds": round(train_sec, 2),
            "avg_inference_ms_per_image": round(infer_ms, 3),
        })

    with open(REPORTS_DIR / "baseline_comparison.json", "w") as f:
        json.dump(results, f, indent=2)

    with open(REPORTS_DIR / "baseline_comparison.csv", "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        writer.writeheader()
        writer.writerows(results)

    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
