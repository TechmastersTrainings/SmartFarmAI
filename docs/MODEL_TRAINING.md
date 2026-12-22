# Model Training & Evaluation Documentation

## Dataset & Split
- **Total images**: 1,251 (`650` elephant, `601` non-elephant) from Google Open Images V7, `256 × 256` RGB JPEG.
- **Split**: Stratified `70%` train (`875`), `15%` validation (`188`), `15%` test (`188`) with `random_seed=42` (`reports/dataset_split.csv`).
- **Leakage prevention**: 0 exact SHA-256 duplicates and 0 near-duplicates (`dHash <= 4`) found (`reports/duplicate_report.csv`).

## CNN Architecture (Report Section 4.3.2)
- Input: `256 × 256 × 3` RGB, rescaled by `1/255.0` to `[0, 1]`
- Conv2D(32, 3×3, ReLU) → MaxPooling2D(2×2)
- Conv2D(64, 3×3, ReLU) → MaxPooling2D(2×2)
- Conv2D(128, 3×3, ReLU) → MaxPooling2D(2×2)
- Flatten → Dense(256, ReLU) → Dropout(0.5) → Dense(1, Sigmoid)
- Optimizer: Adam (`lr=0.001`), Loss: Binary Crossentropy
- Max Epochs: `50`, EarlyStopping on `val_accuracy` (`patience=8`, `restore_best_weights=True`)

## Artifacts Produced
- `models/elephant_detection.keras` (distributed via GitHub Releases; checksum in `models/checksums.sha256`)
- `models/class_mapping.json`
- `models/model_config.json`
- `reports/evaluation_metrics.json`
- `reports/training_history.json`
- `reports/training_curves.png`
- `reports/confusion_matrix.png`
- `reports/fp_fn_analysis.csv`
- `reports/baseline_comparison.json` & `reports/baseline_comparison.csv`
