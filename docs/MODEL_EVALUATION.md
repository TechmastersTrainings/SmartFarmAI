# Model Evaluation Report (V1 Baseline vs V2 Improved)

## Architecture (Strictly Preserved — Report Section 4.3.2)
`Input(256×256×3 RGB) → Conv2D(32, 3×3, ReLU) → MaxPool(2×2) → Conv2D(64, 3×3, ReLU) → MaxPool(2×2) → Conv2D(128, 3×3, ReLU) → MaxPool(2×2) → Flatten → Dense(256, ReLU) → Dropout(0.5) → Dense(1, Sigmoid)`
- Optimizer: Adam (`initial lr=0.001` with `ReduceLROnPlateau` in V2), Loss: Binary Crossentropy.

## V1 Baseline vs V2 Improved CNN

| Metric | V1 (Original `dataset/`) | V2 (Cleaned `dataset_v2/` + Augmentation) | Target |
|---|---:|---:|---:|
| Training Accuracy | 70.86% | **79.31%** | — |
| Validation Accuracy | 75.53% | **79.26%** | ≥ 90% |
| Independent Test Accuracy | 62.77% | **72.34%** | ≥ 90% |
| Precision | 64.00% | **73.00%** | ≥ 85% |
| Recall (Elephant) | 65.31% | **74.49%** | ≥ 95% |
| F1-Score | 64.65% | **73.74%** | ≥ 90% |
| False Positive Rate | 40.00% | **30.00%** | — |
| False Negative Rate | 34.69% | **25.51%** | ≤ 5% |
| ROC AUC / PR AUC | — | **0.8141 / 0.8240** | — |
| Best Epoch / Total | 9 / 17 | 17 / 27 | ≤ 50 |
| Training Duration | 378.41 s | 657.07 s | — |
| Model Size / Latency | 338.62 MB / — | 338.62 MB / 7.66 ms/img | — |

- **V2 Confusion Matrix** (`threshold=0.29` calibrated on validation set): `[[63, 27], [25, 73]]` (`27` FP, `25` FN).

## Baseline Algorithm Comparison (`dataset_v2`)

| Algorithm | Train Acc | Val Acc | Test Acc | Precision | Recall | F1-Score |
|---|---:|---:|---:|---:|---:|---:|
| **Custom 3-Block CNN (V2)** | 79.31% | 79.26% | **72.34%** | 0.7300 | 0.7449 | **0.7374** |
| **SVM (RBF, 64×64×3)** | 91.66% | 71.81% | 70.74% | 0.7216 | 0.7143 | 0.7179 |
| **KNN (k=5, 64×64×3)** | 71.20% | 56.91% | 59.04% | 0.5714 | 0.8571 | 0.6857 |
| **Logistic Regression (64×64×3)** | 100.00% | 63.30% | 63.30% | 0.6465 | 0.6531 | 0.6497 |

## Limitations & Next Steps
While cleaning `dataset_v2` (+9.57 pp test accuracy) and adding training augmentation/LR scheduling significantly improved generalization, the shallow 3-layer-from-scratch CNN (~88M parameters in `Flatten → Dense(256)`) trained on 875 unconstrained Open Images V7 photos did not reach the ≥90% target. Achieving ≥90% accuracy on diverse real-world scenes requires either a substantially larger curated dataset or transfer learning (e.g., MobileNetV2/ResNet50, currently out of scope per Section 7).
