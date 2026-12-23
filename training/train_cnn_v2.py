"""Train and evaluate the improved CNN (v2) on dataset_v2 while strictly preserving the report's architecture."""

import csv
import hashlib
import json
import os
import random
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import tensorflow as tf
from sklearn.metrics import (
    accuracy_score,
    auc,
    average_precision_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_curve,
)


SEED = 42
IMG_SIZE = (256, 256)
BATCH_SIZE = 32
MAX_EPOCHS = 50
INITIAL_LR = 0.001
EARLY_STOPPING_PATIENCE = 10

DATASET_DIR = Path("dataset_v2")
SPLIT_CSV = Path("reports/dataset_v2_split.csv")
MODELS_DIR = Path("models")
REPORTS_DIR = Path("reports")


def set_reproducibility(seed: int = SEED) -> None:
    os.environ["PYTHONHASHSEED"] = str(seed)
    random.seed(seed)
    np.random.seed(seed)
    tf.random.set_seed(seed)


def load_split_rows(split_csv: Path) -> dict[str, list[tuple[str, int]]]:
    splits: dict[str, list[tuple[str, int]]] = {"train": [], "val": [], "test": []}
    with open(split_csv, newline="") as f:
        for row in csv.DictReader(f):
            full_path = str((DATASET_DIR / row["rel_path"]).resolve())
            splits[row["split"]].append((full_path, int(row["label"])))
    return splits


def make_tf_dataset(
    items: list[tuple[str, int]],
    batch_size: int,
    shuffle: bool = False,
    augment: bool = False,
) -> tf.data.Dataset:
    paths = [p for p, _ in items]
    labels = [l for _, l in items]
    ds = tf.data.Dataset.from_tensor_slices((paths, labels))

    if shuffle:
        ds = ds.shuffle(buffer_size=len(items), seed=SEED, reshuffle_each_iteration=True)

    aug_layer = None
    if augment:
        aug_layer = tf.keras.Sequential([
            tf.keras.layers.RandomFlip("horizontal", seed=SEED),
            tf.keras.layers.RandomRotation(0.08, seed=SEED),
            tf.keras.layers.RandomZoom(0.10, seed=SEED),
            tf.keras.layers.RandomTranslation(0.08, 0.08, seed=SEED),
            tf.keras.layers.RandomContrast(0.15, seed=SEED),
        ])

    def _load(path: tf.Tensor, label: tf.Tensor):
        raw = tf.io.read_file(path)
        img = tf.image.decode_jpeg(raw, channels=3)
        img = tf.image.resize(img, IMG_SIZE)
        img = tf.cast(img, tf.float32) / 255.0
        if augment:
            img = tf.image.random_brightness(img, max_delta=0.10, seed=SEED)
            img = tf.clip_by_value(img, 0.0, 1.0)
        return img, tf.cast(label, tf.float32)

    ds = ds.map(_load, num_parallel_calls=tf.data.AUTOTUNE)
    ds = ds.batch(batch_size)
    if augment and aug_layer is not None:
        ds = ds.map(lambda x, y: (tf.clip_by_value(aug_layer(x, training=True), 0.0, 1.0), y),
                    num_parallel_calls=tf.data.AUTOTUNE)
    return ds.prefetch(tf.data.AUTOTUNE)


def build_report_cnn() -> tf.keras.Model:
    """Strictly preserve the custom CNN architecture from Report Section 4.3.2."""
    model = tf.keras.Sequential([
        tf.keras.layers.Input(shape=(IMG_SIZE[0], IMG_SIZE[1], 3)),
        tf.keras.layers.Conv2D(32, (3, 3), activation="relu"),
        tf.keras.layers.MaxPooling2D(pool_size=(2, 2)),
        tf.keras.layers.Conv2D(64, (3, 3), activation="relu"),
        tf.keras.layers.MaxPooling2D(pool_size=(2, 2)),
        tf.keras.layers.Conv2D(128, (3, 3), activation="relu"),
        tf.keras.layers.MaxPooling2D(pool_size=(2, 2)),
        tf.keras.layers.Flatten(),
        tf.keras.layers.Dense(256, activation="relu"),
        tf.keras.layers.Dropout(0.5),
        tf.keras.layers.Dense(1, activation="sigmoid"),
    ])
    model.compile(
        optimizer=tf.keras.optimizers.Adam(learning_rate=INITIAL_LR),
        loss="binary_crossentropy",
        metrics=["accuracy"],
    )
    return model


def calibrate_threshold_on_val(y_val: np.ndarray, p_val: np.ndarray) -> float:
    """Select threshold on validation set balancing F1 and >=95% elephant recall if achievable."""
    best_t = 0.50
    best_score = -1.0
    for t in np.linspace(0.25, 0.75, 51):
        pred = (p_val >= t).astype(int)
        rec = recall_score(y_val, pred, zero_division=0)
        f1 = f1_score(y_val, pred, zero_division=0)
        score = f1 + (0.05 if rec >= 0.90 else 0.0)
        if score > best_score:
            best_score = score
            best_t = float(round(t, 2))
    return best_t


def save_plots(history: dict, cm: np.ndarray, y_true: np.ndarray, y_prob: np.ndarray) -> dict:
    # 1. Accuracy & Loss curves
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
    epochs = range(1, len(history["accuracy"]) + 1)
    axes[0].plot(epochs, history["accuracy"], label="Train Accuracy")
    axes[0].plot(epochs, history["val_accuracy"], label="Val Accuracy")
    axes[0].set_title("CNN v2 Training & Validation Accuracy")
    axes[0].set_xlabel("Epoch")
    axes[0].set_ylabel("Accuracy")
    axes[0].legend()
    axes[0].grid(True, alpha=0.3)

    axes[1].plot(epochs, history["loss"], label="Train Loss")
    axes[1].plot(epochs, history["val_loss"], label="Val Loss")
    axes[1].set_title("CNN v2 Training & Validation Loss")
    axes[1].set_xlabel("Epoch")
    axes[1].set_ylabel("Loss")
    axes[1].legend()
    axes[1].grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(REPORTS_DIR / "training_curves.png", dpi=150)
    plt.close(fig)

    # 2. Confusion Matrix
    fig, ax = plt.subplots(figsize=(5.5, 4.5))
    im = ax.imshow(cm, interpolation="nearest", cmap=plt.cm.Blues)
    ax.figure.colorbar(im, ax=ax)
    classes = ["non_elephant (0)", "elephant (1)"]
    ax.set(xticks=[0, 1], yticks=[0, 1], xticklabels=classes, yticklabels=classes,
           ylabel="True Label", xlabel="Predicted Label", title="CNN v2 Test Confusion Matrix")
    thresh = cm.max() / 2.0
    for i in range(2):
        for j in range(2):
            ax.text(j, i, format(cm[i, j], "d"), ha="center", va="center",
                    color="white" if cm[i, j] > thresh else "black", fontsize=14)
    fig.tight_layout()
    fig.savefig(REPORTS_DIR / "confusion_matrix.png", dpi=150)
    plt.close(fig)

    # 3. ROC & Precision-Recall Curves
    fpr, tpr, _ = roc_curve(y_true, y_prob)
    roc_auc = float(auc(fpr, tpr))
    prec_curve, rec_curve, _ = precision_recall_curve(y_true, y_prob)
    pr_auc = float(average_precision_score(y_true, y_prob))

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
    axes[0].plot(fpr, tpr, label=f"ROC AUC = {roc_auc:.4f}")
    axes[0].plot([0, 1], [0, 1], "k--", alpha=0.4)
    axes[0].set_title("ROC Curve (Test Set)")
    axes[0].set_xlabel("False Positive Rate")
    axes[0].set_ylabel("True Positive Rate")
    axes[0].legend()
    axes[0].grid(True, alpha=0.3)

    axes[1].plot(rec_curve, prec_curve, label=f"AP = {pr_auc:.4f}")
    axes[1].set_title("Precision-Recall Curve (Test Set)")
    axes[1].set_xlabel("Recall")
    axes[1].set_ylabel("Precision")
    axes[1].legend()
    axes[1].grid(True, alpha=0.3)
    fig.tight_layout()
    fig.savefig(REPORTS_DIR / "roc_pr_curves.png", dpi=150)
    plt.close(fig)

    return {"roc_auc": round(roc_auc, 4), "pr_auc": round(pr_auc, 4)}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    set_reproducibility(SEED)
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    splits = load_split_rows(SPLIT_CSV)
    train_ds = make_tf_dataset(splits["train"], BATCH_SIZE, shuffle=True, augment=True)
    val_ds = make_tf_dataset(splits["val"], BATCH_SIZE, shuffle=False, augment=False)
    test_ds = make_tf_dataset(splits["test"], BATCH_SIZE, shuffle=False, augment=False)

    model = build_report_cnn()
    summary_lines = []
    model.summary(print_fn=lambda line: summary_lines.append(line))
    (REPORTS_DIR / "model_summary.txt").write_text("\n".join(summary_lines) + "\n")

    model_path = MODELS_DIR / "elephant_detection.keras"
    callbacks = [
        tf.keras.callbacks.ModelCheckpoint(
            filepath=str(model_path),
            monitor="val_accuracy",
            mode="max",
            save_best_only=True,
            verbose=1,
        ),
        tf.keras.callbacks.EarlyStopping(
            monitor="val_accuracy",
            mode="max",
            patience=EARLY_STOPPING_PATIENCE,
            restore_best_weights=True,
            verbose=1,
        ),
        tf.keras.callbacks.ReduceLROnPlateau(
            monitor="val_loss",
            factor=0.5,
            patience=4,
            min_lr=1e-5,
            verbose=1,
        ),
    ]

    t0 = time.perf_counter()
    hist = model.fit(train_ds, validation_data=val_ds, epochs=MAX_EPOCHS, callbacks=callbacks, verbose=2)
    duration_sec = time.perf_counter() - t0

    best_model = tf.keras.models.load_model(model_path)

    # Validation threshold calibration
    y_val = np.array([lbl for _, lbl in splits["val"]])
    p_val = best_model.predict(val_ds, verbose=0).flatten()
    calibrated_thresh = calibrate_threshold_on_val(y_val, p_val)

    # Independent test evaluation + latency
    y_true = np.array([lbl for _, lbl in splits["test"]])
    t_inf0 = time.perf_counter()
    y_prob = best_model.predict(test_ds, verbose=0).flatten()
    infer_ms = ((time.perf_counter() - t_inf0) / len(y_true)) * 1000.0
    y_pred = (y_prob >= calibrated_thresh).astype(int)

    cm = confusion_matrix(y_true, y_pred)
    tn, fp, fn, tp = cm.ravel()
    fpr_val = float(fp / (fp + tn)) if (fp + tn) > 0 else 0.0
    fnr_val = float(fn / (fn + tp)) if (fn + tp) > 0 else 0.0

    history_dict = {k: [float(v) for v in vals] for k, vals in hist.history.items()}
    best_epoch = int(np.argmax(history_dict["val_accuracy"])) + 1
    with open(REPORTS_DIR / "training_history.json", "w") as f:
        json.dump(history_dict, f, indent=2)

    curve_aucs = save_plots(history_dict, cm, y_true, y_prob)

    fp_fn_rows = []
    for (abs_path, true_lbl), prob, pred_lbl in zip(splits["test"], y_prob, y_pred):
        if true_lbl != pred_lbl:
            err_type = "FP" if pred_lbl == 1 else "FN"
            fp_fn_rows.append([err_type, Path(abs_path).parent.name + "/" + Path(abs_path).name,
                               int(true_lbl), int(pred_lbl), round(float(prob), 4)])
    with open(REPORTS_DIR / "fp_fn_analysis.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["error_type", "image", "true_label", "pred_label", "elephant_probability"])
        w.writerows(fp_fn_rows)

    checksum = sha256_file(model_path)
    (MODELS_DIR / "checksums.sha256").write_text(f"{checksum}  elephant_detection.keras\n")

    model_config = {
        "input_shape": [256, 256, 3],
        "color_space": "RGB",
        "normalization": "divide_by_255",
        "rescale_factor": 1.0 / 255.0,
        "default_threshold": calibrated_thresh,
        "model_file": "elephant_detection.keras",
        "random_seed": SEED,
        "dataset_version": "dataset_v2",
    }
    with open(MODELS_DIR / "model_config.json", "w") as f:
        json.dump(model_config, f, indent=2)

    metrics = {
        "model_version": "v2",
        "model_architecture": "Custom 3-Block CNN (Report Section 4.3.2)",
        "seed": SEED,
        "epochs_run": len(history_dict["accuracy"]),
        "best_epoch": best_epoch,
        "training_duration_seconds": round(duration_sec, 2),
        "calibrated_threshold": calibrated_thresh,
        "best_train_accuracy": round(float(history_dict["accuracy"][best_epoch - 1]), 4),
        "best_val_accuracy": round(float(history_dict["val_accuracy"][best_epoch - 1]), 4),
        "test_accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "test_precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "test_recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "test_f1_score": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "false_positive_rate": round(fpr_val, 4),
        "false_negative_rate": round(fnr_val, 4),
        "confusion_matrix": cm.tolist(),
        "false_positives": int(fp),
        "false_negatives": int(fn),
        "avg_inference_ms_per_image": round(infer_ms, 2),
        "model_size_mb": round(model_path.stat().st_size / (1024 * 1024), 2),
        "sha256": checksum,
        **curve_aucs,
        "classification_report": classification_report(
            y_true, y_pred, target_names=["non_elephant", "elephant"], output_dict=True
        ),
    }
    with open(REPORTS_DIR / "evaluation_metrics.json", "w") as f:
        json.dump(metrics, f, indent=2)

    print("\n=== CNN V2 EVALUATION SUMMARY ===")
    print(json.dumps({k: v for k, v in metrics.items() if k != "classification_report"}, indent=2))


if __name__ == "__main__":
    main()
