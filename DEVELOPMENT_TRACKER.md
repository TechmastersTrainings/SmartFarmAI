# DEVELOPMENT TRACKER — SmartFarmAI

| Area | Task | Status | Notes / Verification |
|---|---|---|---|
| **Environment** | `.venv` Python 3.12.4 & dependencies | Done | Verified; `requirements-runtime.txt` & `requirements-training.txt` separated |
| **Dataset** | Integrity, dedup, contact sheets, split | Done | 1,251 valid 256×256 RGB; 0 duplicates; 10 contact sheets; 70/15/15 split |
| **Dataset** | Human review of CLIP-flagged images | Pending (Human) | Contact sheets in `dataset_review/contact_sheets/` |
| **ML Training** | Custom 3-block CNN + evaluation | Done | 62.77% test acc, 75.53% val acc; `models/elephant_detection.keras` saved |
| **ML Training** | SVM, KNN, Logistic Regression baselines | Done | SVM 57.98%, KNN 54.79%, LR 55.85% (`reports/baseline_comparison.json`) |
| **Python App** | Detection, camera, serial, config, logging | Done | `src/main.py` verified via `pytest` and `--image` CLI |
| **Firmware** | `SmartFarmUNO.ino` complete firmware | Done (Written) | Arduino IDE compile/upload pending (`arduino-cli` not installed) |
| **Tests** | Software test suite (`pytest -v`) | Passed (7/7) | Config, dataset split, serial sim, cooldown, camera backends, model load |
| **Windows** | `setup_windows.bat`, `run_windows.bat`, guide | Done (Created) | Execution on target Windows PC pending |
| **Hardware** | YL-69 `~1022` fix, LCD `0x27`, GSM, relay loads | Pending (Hardware) | External adapter OFF; relay `COM` wires isolated |
| **GitHub** | Push `main` & release `elephant_detection.keras` | In Progress | Remote `TechmastersTrainings/SmartFarmAI.git` |
