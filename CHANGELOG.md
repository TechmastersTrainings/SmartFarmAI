# Changelog

## [1.1.0] - 2026-12-23
### Added
- Cleaned versioned dataset (`dataset_v2/`, 650 elephant + 601 non-elephant) removing 301 GT-contaminated negatives, 228 CLIP-flagged negatives, and 776 non-real elephant candidates (`training/build_clean_dataset_v2.py`).
- Improved CNN training pipeline (`training/train_cnn_v2.py`) with training-only geometric/color augmentation, `ReduceLROnPlateau`, validation threshold calibration (`0.29`), ROC/PR curves, and V1 baseline preservation (`reports/v1_baseline/`).
- Standalone Arduino diagnostic sketches (`I2CScanner.ino`, `LCDTest.ino`) and actual `arduino-cli 1.6.1` compilation verification (`reports/firmware_compile_log.txt`).
- New documentation: `DATASET_QUALITY_REPORT.md`, `MODEL_EVALUATION.md`, `SOFTWARE_TEST_REPORT.md`, `FIRMWARE_COMPILATION_REPORT.md`, `PHYSICAL_INTEGRATION_CHECKLIST.md`, `FINAL_READINESS_REPORT.md`.

### Improved
- CNN test accuracy improved from `62.77%` (V1) to **`72.34%`** (V2, `79.26%` val accuracy, `0.8141` ROC AUC).
- Hardened `SmartFarmUNO.ino`: explicit `ARM_PUMP`/`DISARM_PUMP`/`STOP_PUMP` (safe disarmed default), loop-level 10 s timeout, conservative `>=1021` soil handling, `DIAG_SOIL`, `VERSION`, and 64-byte buffer overflow guard.
- Hardened `serial_protocol.py` (device handshake, prefix-correlated responses, async stashing, reconnection) and `detector.py` (SHA-256 checksum verification, input shape validation).
- Expanded `tests/test_smartfarm.py` to 10 regression tests and made Windows `.bat` scripts space-safe.

## [1.0.0] - 2026-12-23
### Added
- Initial release with dataset validation, custom 3-block CNN (`62.77%` test accuracy), baseline models, Python detection & serial app, Arduino UNO firmware, Windows deployment scripts, and 7 pytest tests.
