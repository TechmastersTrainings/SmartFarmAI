@echo off
setlocal

pushd "%~dp0.."

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] ".venv" not found. Run "scripts\setup_windows.bat" first.
    popd
    exit /b 1
)

if not exist "models\elephant_detection.keras" (
    echo [ERROR] Trained model "models\elephant_detection.keras" is missing.
    echo Download it from GitHub Releases and place it in "models\elephant_detection.keras".
    popd
    exit /b 1
)

echo Starting SmartFarmAI...
".venv\Scripts\python.exe" -m src.main %*
set EXIT_CODE=%ERRORLEVEL%
popd
exit /b %EXIT_CODE%
