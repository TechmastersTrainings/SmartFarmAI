@echo off
setlocal enabledelayedexpansion

pushd "%~dp0.."
echo ============================================
echo   SmartFarmAI - Windows Runtime Setup
echo ============================================
echo Working directory: "%CD%"

where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python 3.10-3.12 not found in PATH.
    echo Install 64-bit Python from https://www.python.org/downloads/windows/ and check "Add python.exe to PATH".
    popd
    exit /b 1
)

python --version

if not exist ".venv\Scripts\python.exe" (
    echo Creating Windows virtual environment in ".venv" ...
    python -m venv ".venv"
    if errorlevel 1 (
        echo [ERROR] Failed to create virtual environment.
        popd
        exit /b 1
    )
) else (
    echo Existing ".venv" found. Reusing it.
)

call ".venv\Scripts\activate.bat"
if errorlevel 1 (
    echo [ERROR] Failed to activate ".venv".
    popd
    exit /b 1
)

echo Upgrading pip...
".venv\Scripts\python.exe" -m pip install --upgrade pip

echo Installing Windows runtime dependencies from requirements-runtime.txt ...
".venv\Scripts\pip.exe" install -r "requirements-runtime.txt"
if errorlevel 1 (
    echo [ERROR] Dependency installation failed. Verify Python 3.10-3.12 64-bit and internet access.
    popd
    exit /b 1
)

if not exist ".env" (
    if exist ".env.example" (
        copy ".env.example" ".env" >nul
        echo Created ".env" from ".env.example". Review CAMERA_INDEX and SERIAL_PORT.
    )
)

if not exist "models\elephant_detection.keras" (
    echo.
    echo [WARNING] "models\elephant_detection.keras" not found!
    echo Download it from GitHub Releases and verify SHA-256 against "models\checksums.sha256".
)

echo.
echo Setup complete. Run "scripts\run_windows.bat" to start SmartFarmAI.
popd
endlocal
