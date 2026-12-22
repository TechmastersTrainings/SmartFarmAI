# Changelog

## [1.0.0] - 2026-12-23
### Added
- Dataset validation, exact/near-duplicate detection, contact sheet generation, and leakage-free 70/15/15 split (`training/validate_dataset.py`).
- Custom 3-block CNN training & evaluation pipeline matching Report Section 4.3.2 (`training/train_cnn.py`).
- Comparative SVM, KNN, and Logistic Regression baseline script (`training/train_baselines.py`).
- Cross-platform real-time wildlife detection & USB serial application (`src/main.py`, `src/detection/`, `src/communication/`, `src/utilities/`).
- Complete Arduino UNO firmware (`firmware/SmartFarmUNO/SmartFarmUNO.ino`) with active-LOW fail-safe startup, 10 s irrigation lockout, soil fault protection, bounded buzzer alarm, and GSM scaffolding.
- Windows deployment scripts (`scripts/setup_windows.bat`, `scripts/run_windows.bat`) and full documentation (`docs/`).
- Automated pytest suite (`tests/test_smartfarm.py`).
