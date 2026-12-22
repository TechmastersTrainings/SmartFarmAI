# macOS Development Setup

The MacBook Air M1 (16 GB RAM) is the development and model-training environment.

## Environment
- Python `3.12.4` inside `.venv`
- Training dependencies: `requirements-training.txt`
- Runtime dependencies: `requirements-runtime.txt`

## Common Commands
```bash
# Activate environment
source .venv/bin/activate

# 1. Validate dataset & generate leakage-free splits + contact sheets
python training/validate_dataset.py

# 2. Train custom CNN (Report Section 4.3.2)
python training/train_cnn.py

# 3. Train SVM / KNN / Logistic Regression baselines
python training/train_baselines.py

# 4. Run live camera detection in simulation mode
python -m src.main --simulate

# 5. Run automated software tests
pytest -v
```
