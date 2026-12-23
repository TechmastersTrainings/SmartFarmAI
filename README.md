# SmartFarmAI

**An Integrated IoT and ML-Driven Smart Farm Monitoring and Wildlife Intrusion Detection System**

This repository implements the dual-subsystem architecture from the project report:
1. **ML Wildlife Intrusion Detection Subsystem** (`src/`): Cross-platform Python application using OpenCV and a custom 3-block Keras CNN (`256×256×3` RGB) with consecutive-frame confirmation, alert cooldown, event logging, and USB serial communication.
2. **IoT Farm Monitoring & Irrigation Subsystem** (`firmware/SmartFarmUNO/SmartFarmUNO.ino`): Arduino UNO R3 firmware interfacing with DHT11 (`D2`), digital LDR (`D3`), YL-69 soil moisture (`A0`), 16×2 I2C LCD (`0x27` on `A4`/`A5`), active-LOW pump relay (`D5`), active-LOW buzzer relay (`D6`), and GSM SMS scaffolding.

---

## Measured Model Evaluation (V1 vs V2 Cleaned Dataset)

Dataset: **1,251** images (`650` elephant, `601` non-elephant), `256×256` RGB JPEG, leakage-free `70/15/15` split (`875` train / `188` val / `188` test, `seed=42`).

| Model | Train Acc | Val Acc | Test Acc | Test Precision | Test Recall | Test F1 |
|---|---:|---:|---:|---:|---:|---:|
| **Custom 3-Block CNN (V2)** (Best Epoch 17/27) | 79.31% | **79.26%** | **72.34%** | 0.7300 | 0.7449 | **0.7374** |
| **Custom 3-Block CNN (V1 Baseline)** | 70.86% | 75.53% | 62.77% | 0.6400 | 0.6531 | 0.6465 |
| **SVM (RBF, 64×64×3, V2)** | 91.66% | 71.81% | 70.74% | 0.7216 | 0.7143 | 0.7179 |
| **KNN (k=5, 64×64×3, V2)** | 71.20% | 56.91% | 59.04% | 0.5714 | 0.8571 | 0.6857 |
| **Logistic Regression (64×64×3, V2)** | 100.00% | 63.30% | 63.30% | 0.6465 | 0.6531 | 0.6497 |

> [!NOTE]
> These are the actual measured metrics on the replacement Open Images V7 dataset prior to human review of CLIP-flagged images (`dataset_review/contact_sheets/`). They are not the historical figures from the original report.

---

## Quick Start

### Windows Deployment (Target Runtime)
See [docs/WINDOWS_SETUP.md](docs/WINDOWS_SETUP.md):
```bat
scripts\setup_windows.bat
scripts\run_windows.bat --simulate
```
Download `elephant_detection.keras` (`339 MB`) from **GitHub Releases** (`v1.0.0`) and verify against `models/checksums.sha256`.

### macOS Development
See [docs/MACOS_SETUP.md](docs/MACOS_SETUP.md):
```bash
source .venv/bin/activate
pytest -v
python -m src.main --simulate
```

## Documentation Index
- [Windows Setup Guide](docs/WINDOWS_SETUP.md)
- [macOS Development Guide](docs/MACOS_SETUP.md)
- [Hardware Connections & Pinout](docs/HARDWARE_CONNECTIONS.md)
- [Hardware Safety & Test Procedures](docs/HARDWARE_SAFETY.md)
- [USB Serial Protocol](docs/SERIAL_PROTOCOL.md)
- [Model Training & Evaluation](docs/MODEL_TRAINING.md)
- [Dataset Provenance](docs/DATASET_PROVENANCE.md)
- [Troubleshooting](docs/TROUBLESHOOTING.md)
