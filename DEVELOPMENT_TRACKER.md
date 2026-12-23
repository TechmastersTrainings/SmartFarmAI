# DEVELOPMENT TRACKER — SmartFarmAI

| Area | Task | Status | Notes / Verification |
|---|---|---|---|
| **Environment** | `.venv` Python 3.12.4 & dependencies | Done | Verified; `requirements-runtime.txt` & `requirements-training.txt` separated |
| **Dataset V1** | Original dataset & V1 baseline reports | Preserved | `dataset/` untouched; V1 metrics archived in `reports/v1_baseline/` |
| **Dataset V2** | GT + CLIP cleaning, dedup, 70/15/15 split | Done | 650 elephant + 601 non-elephant = 1,251; 0 duplicates; 0 cross-split leakage |
| **Dataset V2** | Optional visual review of borderline 25 | Pending (Human) | `dataset_review/v2_contact_sheets/elephant_borderline_25.jpg` |
| **ML Training V2** | Custom 3-block CNN + ROC/PR + calibration | Done | 72.34% test acc (+9.57 pp vs V1), 79.26% val acc, 0.8141 ROC AUC |
| **ML Training V2** | SVM, KNN, Logistic Regression baselines | Done | SVM 70.74%, KNN 59.04%, LR 63.30% (`reports/baseline_comparison.json`) |
| **Python App** | Checksum, validation, serial handshake | Done | `detector.py`, `serial_protocol.py` hardened |
| **Firmware** | `SmartFarmUNO.ino` + `I2CScanner` + `LCDTest` | Compiled (0 errors) | `arduino-cli 1.6.1` (`44%` Flash, `28%` SRAM); upload pending |
| **Tests** | Expanded regression suite (`pytest -v`) | Passed (10/10) | Verified on macOS; Windows `.bat` execution pending |
| **Hardware** | YL-69 `~1022` fix, LCD `0x27`, GSM, relay loads | Pending (Hardware) | External adapter OFF; relay `COM` wires isolated; GSM disabled (`0`) |
| **GitHub** | Push `main` & publish Release `v1.1.0` | In Progress | `v1.0.0` preserved |
