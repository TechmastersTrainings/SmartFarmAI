@echo off
setlocal

if not exist ".venv\Scripts\activate.bat" (
    echo [ERROR] .venv not found. Run scripts\setup_windows.bat first.
    exit /b 1
)

call .venv\Scripts\activate.bat

if not exist "models\elephant_detection.keras" (
    echo [ERROR] Trained model models\elephant_detection.keras is missing.
    echo Download it from GitHub Releases and place it in models\elephant_detection.keras.
    exit /b 1
)

echo Starting SmartFarmAI...
python -m src.main %*
endlocal
