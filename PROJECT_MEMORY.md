# PROJECT MEMORY — SmartFarmAI

## Project Identity
- **Title**: An Integrated IoT and ML-Driven Smart Farm Monitoring and Wildlife Intrusion Detection System
- **Local Workspace**: `/Users/sachin/Projects/SmartFarmAI`
- **GitHub Remote**: `https://github.com/TechmastersTrainings/SmartFarmAI.git` (`main`)
- **Dev Environment**: MacBook Air M1 (16 GB RAM), Python `3.12.4` in `.venv`
- **Target Runtime**: Windows 10/11 PC (separate `.venv` using `requirements-runtime.txt`)

## Completed Milestones
1. **Git & Repo Structure**: Initialized Git inside `SmartFarmAI`, created `.gitignore` excluding `.venv/`, `dataset/`, `dataset_review/`, `.env`, and `models/*.keras` (`339 MB`).
2. **Dataset Validation (`training/validate_dataset.py`)**: Verified 1,251 `256×256` RGB JPEGs (`650` elephant, `601` non-elephant), 0 corrupted, 0 exact SHA-256 or near-dHash duplicates, generated 10 review contact sheets in `dataset_review/contact_sheets/`, and wrote leakage-free 70/15/15 split (`reports/dataset_split.csv`, `seed=42`).
3. **CNN & Baseline Training (`training/train_cnn.py`, `training/train_baselines.py`)**:
   - Trained exact 3-block CNN from Report Section 4.3.2 (`32 -> 64 -> 128`, Dense 256, Dropout 0.5, Sigmoid, Adam `lr=0.001`, BCE, early stopping on `val_accuracy`).
   - Best Epoch 9/17 (`378.41s`): Train Acc `70.86%`, Val Acc `75.53%`, Test Acc `62.77%`, F1 `0.6465`, CM `[[54, 36], [34, 64]]`.
   - Saved `models/elephant_detection.keras` (SHA-256: `882b690bfe7befb58fcb5e3f8ec34879c690b5bc4c0b5439fa02c1938b0a2914`), `models/class_mapping.json`, `models/model_config.json`.
   - Baselines on same split: SVM Test `57.98%`, KNN Test `54.79%`, Logistic Regression Test `55.85%`.
4. **Python Application (`src/`)**: Implemented `ElephantDetector`, `AlertStateTracker`, `CameraStream` (`AVFoundation` on macOS, `DSHOW`/`MSMF` on Windows), `ArduinoSerialClient` (with `2.2s` auto-reset wait and `--simulate` mode), `EventLogger`, and `AppConfig`.
5. **Arduino Firmware (`firmware/SmartFarmUNO/SmartFarmUNO.ino`)**: Preserved pins (`D2` DHT11, `D3` LDR, `A0` Soil, `D5` Pump relay active-LOW, `D6` Buzzer relay active-LOW, `A4`/`A5` I2C LCD `0x27`). Added startup `HIGH` fail-safe, 10s pump lockout + `RESET_PUMP_LOCKOUT`, soil fault guard (`>=1021`), bounded buzzer, and `#define ENABLE_GSM_MODEM 0` guard.
6. **Software Tests (`tests/test_smartfarm.py`)**: 7/7 pytest tests passed + single-image CLI inference verified (`elephant_0001.jpg -> elephant, 0.7573`).

## Remaining Human / Windows / Physical Hardware Blockers
- **Human Dataset Review**: Inspect `dataset_review/contact_sheets/` and `dataset_review/review_report.csv`, replace non-real elephant images (statues/toys/cartoons), and retrain CNN.
- **Physical Hardware**: Diagnose YL-69 `~1022` soil reading, verify I2C LCD `0x27`, verify GSM model/power/wiring before enabling `ENABLE_GSM_MODEM`, verify pump/buzzer/adapter ratings before reconnecting relay `COM` wires, compile & upload `SmartFarmUNO.ino` via Arduino IDE.
- **Windows Deployment**: Run `scripts\setup_windows.bat`, download `elephant_detection.keras` from GitHub Releases, test Windows webcam & COM port.

## Checkpoint v1.1.0 (2026-12-23)
- **V1 Baseline Preserved**: All V1 reports archived in `reports/v1_baseline/` (`62.77%` test acc).
- **Cleaned Dataset V2 (`dataset_v2/`)**: Built using Open Images V7 GT + CLIP (`650` elephant, `601` non-elephant, `1,251` total; removed `301` GT-contaminated negatives, `228` CLIP-flagged negatives, `776` non-real elephant candidates, `191` duplicates/corrupt). Split: `875` train / `188` val / `188` test (`seed=42`).
- **CNN V2**: Exact Report Section 4.3.2 architecture with augmentation + `ReduceLROnPlateau` + val-calibrated threshold (`0.29`). Best Epoch 17/27 (`657.07s`): Train `79.31%`, Val `79.26%`, Test **`72.34%`**, Precision `73.00%`, Recall `74.49%`, F1 `73.74%`, ROC AUC `0.8141`, PR AUC `0.8240`, Latency `7.66 ms/img`, Size `338.62 MB`, SHA-256 `82538851edce7375185c6c7c82034e8c0358cfa947fffb1f3d9bb699e55ba523`.
- **Firmware Compilation**: Installed `arduino-cli 1.6.1`, `arduino:avr@1.8.8`, and libraries into `.arduino_user/`; compiled `SmartFarmUNO.ino` (`14,474 B` Flash 44%, `576 B` SRAM 28%), `I2CScanner.ino`, and `LCDTest.ino` with 0 errors.
- **Tests**: `10/10` pytest tests passed (`tests/test_smartfarm.py`).
