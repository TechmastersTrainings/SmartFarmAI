# SmartFarmAI

**An Integrated IoT and ML-Driven Smart Farm Monitoring and Wildlife Intrusion Detection System**

This repository implements the dual-subsystem architecture from the project report:
1. **ML Wildlife Intrusion Detection Subsystem** (`src/`): Cross-platform Python application using OpenCV and a custom 3-block Keras CNN (`256×256×3` RGB) with consecutive-frame confirmation, alert cooldown, event logging, and USB serial communication.
2. **IoT Farm Monitoring & Irrigation Subsystem** (`firmware/SmartFarmUNO/SmartFarmUNO.ino`): Arduino UNO R3 firmware interfacing with DHT11 (`D2`), digital LDR (`D3`), YL-69 soil moisture (`A0`), 16×2 I2C LCD (`0x27` on `A4`/`A5`), active-LOW pump relay (`D5`), active-LOW buzzer relay (`D6`), and GSM SMS scaffolding.

---

## Measured Model Evaluation (Replacement Google Open Images V7 Dataset)

Dataset: **1,251** images (`650` elephant, `601` non-elephant), `256×256` RGB JPEG, leakage-free `70/15/15` split (`875` train / `188` val / `188` test, `seed=42`).

| Model | Train Acc | Val Acc | Test Acc | Test Precision | Test Recall | Test F1 |
|---|---:|---:|---:|---:|---:|---:|
| **Custom 3-Block CNN** (Best Epoch 9/17) | 70.86% | 75.53% | **62.77%** | 0.6400 | 0.6531 | **0.6465** |
| **SVM (RBF, 64×64×3)** | 88.34% | 67.55% | 57.98% | 0.5979 | 0.5918 | 0.5949 |
| **KNN (k=5, 64×64×3)** | 71.66% | 65.43% | 54.79% | 0.5461 | 0.7857 | 0.6444 |
| **Logistic Regression (64×64×3)** | 100.00% | 55.85% | 55.85% | 0.5728 | 0.6020 | 0.5871 |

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
