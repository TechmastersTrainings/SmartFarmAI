@echo off
setlocal enabledelayedexpansion

echo ============================================
echo   SmartFarmAI - Windows Runtime Setup
echo ============================================

where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python 3.10+ not found in PATH.
    echo Install Python from https://www.python.org/downloads/windows/ and check "Add Python to PATH".
    exit /b 1
)

python --version

if not exist ".venv" (
    echo Creating Windows virtual environment in .venv ...
    python -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Failed to create virtual environment.
        exit /b 1
    )
) else (
    echo Existing .venv found. Reusing it.
)

call .venv\Scripts\activate.bat
if errorlevel 1 (
    echo [ERROR] Failed to activate .venv.
    exit /b 1
)

echo Upgrading pip...
python -m pip install --upgrade pip

echo Installing Windows runtime dependencies from requirements-runtime.txt ...
pip install -r requirements-runtime.txt
if errorlevel 1 (
    echo [ERROR] Dependency installation failed.
    exit /b 1
)

if not exist ".env" (
    if exist ".env.example" (
        copy .env.example .env >nul
        echo Created .env from .env.example. Please review CAMERA_INDEX and SERIAL_PORT.
    )
)

if not exist "models\elephant_detection.keras" (
    echo.
    echo [WARNING] models\elephant_detection.keras not found!
    echo Download the trained model from GitHub Releases and verify SHA-256 against models\checksums.sha256.
)

echo.
echo Setup complete. Run scripts\run_windows.bat to start SmartFarmAI.
endlocal
