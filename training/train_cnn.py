"""Train the custom CNN specified in the project report and evaluate on the test split."""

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
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)


SEED = 42
IMG_SIZE = (256, 256)
BATCH_SIZE = 32
MAX_EPOCHS = 50
LEARNING_RATE = 0.001
EARLY_STOPPING_PATIENCE = 8

DATASET_DIR = Path("dataset")
SPLIT_CSV = Path("reports/dataset_split.csv")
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

    def _load(path: tf.Tensor, label: tf.Tensor):
        raw = tf.io.read_file(path)
        img = tf.image.decode_jpeg(raw, channels=3)
        img = tf.image.resize(img, IMG_SIZE)
        img = tf.cast(img, tf.float32) / 255.0
        if augment:
            img = tf.image.random_flip_left_right(img, seed=SEED)
            img = tf.image.random_brightness(img, max_delta=0.1, seed=SEED)
        return img, tf.cast(label, tf.float32)

    ds = ds.map(_load, num_parallel_calls=tf.data.AUTOTUNE)
    ds = ds.batch(batch_size).prefetch(tf.data.AUTOTUNE)
    return ds


def build_report_cnn() -> tf.keras.Model:
    """Build the exact CNN architecture specified in Section 4.3.2 of the report."""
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
    optimizer = tf.keras.optimizers.Adam(learning_rate=LEARNING_RATE)
    model.compile(
        optimizer=optimizer,
        loss="binary_crossentropy",
        metrics=["accuracy"],
    )
    return model


def plot_training_curves(history: dict, out_path: Path) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.5))
    epochs = range(1, len(history["accuracy"]) + 1)

    axes[0].plot(epochs, history["accuracy"], label="Train Accuracy")
    axes[0].plot(epochs, history["val_accuracy"], label="Val Accuracy")
    axes[0].set_title("CNN Training & Validation Accuracy")
    axes[0].set_xlabel("Epoch")
    axes[0].set_ylabel("Accuracy")
    axes[0].legend()
    axes[0].grid(True, alpha=0.3)

    axes[1].plot(epochs, history["loss"], label="Train Loss")
    axes[1].plot(epochs, history["val_loss"], label="Val Loss")
    axes[1].set_title("CNN Training & Validation Loss")
    axes[1].set_xlabel("Epoch")
    axes[1].set_ylabel("Loss")
    axes[1].legend()
    axes[1].grid(True, alpha=0.3)

    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def plot_confusion_matrix(cm: np.ndarray, out_path: Path) -> None:
    fig, ax = plt.subplots(figsize=(5.5, 4.5))
    im = ax.imshow(cm, interpolation="nearest", cmap=plt.cm.Blues)
    ax.figure.colorbar(im, ax=ax)
    classes = ["non_elephant (0)", "elephant (1)"]
    ax.set(
        xticks=[0, 1],
        yticks=[0, 1],
        xticklabels=classes,
        yticklabels=classes,
        ylabel="True Label",
        xlabel="Predicted Label",
        title="CNN Test Confusion Matrix",
    )
    thresh = cm.max() / 2.0
    for i in range(2):
        for j in range(2):
            ax.text(
                j,
                i,
                format(cm[i, j], "d"),
                ha="center",
                va="center",
                color="white" if cm[i, j] > thresh else "black",
                fontsize=14,
            )
    fig.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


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
    print(
        f"Loaded split counts -> train: {len(splits['train'])}, "
        f"val: {len(splits['val'])}, test: {len(splits['test'])}"
    )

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
    ]

    start_time = time.perf_counter()
    hist = model.fit(
        train_ds,
        validation_data=val_ds,
        epochs=MAX_EPOCHS,
        callbacks=callbacks,
        verbose=2,
    )
    duration_sec = time.perf_counter() - start_time

    # Reload best saved model for independent test evaluation
    best_model = tf.keras.models.load_model(model_path)
    y_true = np.array([label for _, label in splits["test"]])
    y_prob = best_model.predict(test_ds, verbose=0).flatten()
    y_pred = (y_prob >= 0.5).astype(int)

    cm = confusion_matrix(y_true, y_pred)
    test_acc = float(accuracy_score(y_true, y_pred))
    precision = float(precision_score(y_true, y_pred, zero_division=0))
    recall = float(recall_score(y_true, y_pred, zero_division=0))
    f1 = float(f1_score(y_true, y_pred, zero_division=0))

    history_dict = {k: [float(v) for v in vals] for k, vals in hist.history.items()}
    best_epoch = int(np.argmax(history_dict["val_accuracy"])) + 1

    with open(REPORTS_DIR / "training_history.json", "w") as f:
        json.dump(history_dict, f, indent=2)

    plot_training_curves(history_dict, REPORTS_DIR / "training_curves.png")
    plot_confusion_matrix(cm, REPORTS_DIR / "confusion_matrix.png")

    # False positive / false negative analysis
    fp_fn_rows = []
    for (abs_path, true_lbl), prob, pred_lbl in zip(splits["test"], y_prob, y_pred):
        if true_lbl != pred_lbl:
            err_type = "FP" if pred_lbl == 1 else "FN"
            fp_fn_rows.append([
                err_type,
                Path(abs_path).parent.name + "/" + Path(abs_path).name,
                int(true_lbl),
                int(pred_lbl),
                round(float(prob), 4),
            ])

    with open(REPORTS_DIR / "fp_fn_analysis.csv", "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["error_type", "image", "true_label", "pred_label", "elephant_probability"])
        writer.writerows(fp_fn_rows)

    metrics = {
        "model_architecture": "Custom 3-Block CNN (Report Section 4.3.2)",
        "seed": SEED,
        "epochs_run": len(history_dict["accuracy"]),
        "best_epoch": best_epoch,
        "training_duration_seconds": round(duration_sec, 2),
        "best_train_accuracy": round(float(history_dict["accuracy"][best_epoch - 1]), 4),
        "best_val_accuracy": round(float(history_dict["val_accuracy"][best_epoch - 1]), 4),
        "best_train_loss": round(float(history_dict["loss"][best_epoch - 1]), 4),
        "best_val_loss": round(float(history_dict["val_loss"][best_epoch - 1]), 4),
        "test_accuracy": round(test_acc, 4),
        "test_precision": round(precision, 4),
        "test_recall": round(recall, 4),
        "test_f1_score": round(f1, 4),
        "confusion_matrix": cm.tolist(),
        "false_positives": int(cm[0, 1]),
        "false_negatives": int(cm[1, 0]),
        "classification_report": classification_report(
            y_true, y_pred, target_names=["non_elephant", "elephant"], output_dict=True
        ),
    }

    with open(REPORTS_DIR / "evaluation_metrics.json", "w") as f:
        json.dump(metrics, f, indent=2)

    # Save class mappings and preprocessing configuration separately
    class_mapping = {
        "0": "non_elephant",
        "1": "elephant",
        "positive_class": "elephant",
        "positive_index": 1,
    }
    with open(MODELS_DIR / "class_mapping.json", "w") as f:
        json.dump(class_mapping, f, indent=2)

    model_config = {
        "input_shape": [256, 256, 3],
        "color_space": "RGB",
        "normalization": "divide_by_255",
        "rescale_factor": 1.0 / 255.0,
        "default_threshold": 0.5,
        "model_file": "elephant_detection.keras",
        "random_seed": SEED,
    }
    with open(MODELS_DIR / "model_config.json", "w") as f:
        json.dump(model_config, f, indent=2)

    checksum = sha256_file(model_path)
    (MODELS_DIR / "checksums.sha256").write_text(f"{checksum}  elephant_detection.keras\n")

    print("\n=== CNN EVALUATION SUMMARY ===")
    print(json.dumps({k: v for k, v in metrics.items() if k != "classification_report"}, indent=2))
    print(f"Model saved to {model_path} (SHA-256: {checksum})")


if __name__ == "__main__":
    main()
