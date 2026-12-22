# Windows Deployment & Installation Guide

This guide covers deploying **SmartFarmAI** on a Windows PC for real-time wildlife detection and Arduino UNO communication. **Do not copy the macOS `.venv` to Windows**; create a fresh Windows `.venv` using `requirements-runtime.txt` (which excludes training-only packages like FiftyOne, CLIP, PyTorch, and Transformers).

1. **Supported Windows Versions & System Requirements**: Windows 10 or Windows 11 (64-bit), minimum 8 GB RAM, integrated or USB webcam, available USB port for Arduino UNO.
2. **Python Installation**: Download Python 3.10–3.12 (64-bit) from [python.org](https://www.python.org/downloads/windows/).
3. **PATH Configuration**: During Python installation, check **"Add python.exe to PATH"**. Verify in Command Prompt with `python --version` and `pip --version`.
4. **Git Installation**: Install [Git for Windows](https://git-scm.com/download/win) and verify with `git --version`.
5. **Repository Cloning**:
   ```bat
   git clone https://github.com/TechmastersTrainings/SmartFarmAI.git
   cd SmartFarmAI
   ```
6. **Virtual Environment Creation & Activation**:
   ```bat
   python -m venv .venv
   .venv\Scripts\activate.bat
   ```
   *(Or run `scripts\setup_windows.bat` to automate steps 6–7.)*
7. **Windows-Compatible Runtime Dependency Installation**:
   ```bat
   pip install -r requirements-runtime.txt
   ```
8. **Trained Model Installation / Download**:
   Download `elephant_detection.keras` from the repository's **GitHub Releases** page and place it at `models\elephant_detection.keras`. Verify integrity with PowerShell:
   ```powershell
   Get-FileHash models\elephant_detection.keras -Algorithm SHA256
   ```
   Compare against `models\checksums.sha256`.
9. **Camera Permissions**: In Windows **Settings → Privacy & security → Camera**, enable **"Camera access"** and **"Let desktop apps access your camera"**.
10. **Camera Index Selection**: Built-in laptop webcams are usually `CAMERA_INDEX=0`; external USB cameras are often `1` or `2`. Set `CAMERA_INDEX` in `.env` or pass `--camera 1`.
11. **Arduino IDE Installation**: Install Arduino IDE 2.x from [arduino.cc](https://www.arduino.cc/en/software).
12. **Required Arduino Libraries**: In Arduino IDE **Library Manager**, install:
    - `DHT sensor library` (by Adafruit) + `Adafruit Unified Sensor`
    - `LiquidCrystal I2C` (by Frank de Brabander or Marco Schwartz, configured at `0x27`)
13. **CH340 Driver Installation (if required)**: Many Arduino UNO clones use a CH340 USB-to-serial chip. If Device Manager shows an unrecognized USB device, install the official WCH CH340 driver.
14. **COM Port Identification**: Open **Device Manager → Ports (COM & LPT)** and note the Arduino port (e.g., `COM3` or `COM4`).
15. **Arduino Firmware Upload**:
    - Ensure the external 5 V / 12 V adapter is **OFF** and relay `COM` wires are disconnected.
    - Open `firmware\SmartFarmUNO\SmartFarmUNO.ino` in Arduino IDE.
    - Select **Board: Arduino Uno** and the identified **COM Port**, then click **Upload**.
16. **Application Configuration**: Copy `.env.example` to `.env` and set `SERIAL_PORT=AUTO` (or `COM3`), `CAMERA_INDEX=0`, `DETECTION_THRESHOLD=0.50`, `CONFIRMATION_FRAMES=3`.
17. **Application Execution**:
    ```bat
    scripts\run_windows.bat
    ```
    Or with simulation mode (no Arduino attached):
    ```bat
    scripts\run_windows.bat --simulate
    ```
18. **Camera & Serial Troubleshooting**: See `docs\TROUBLESHOOTING.md`. On Windows, `src/detection/camera.py` uses `cv2.CAP_DSHOW` with fallback to `cv2.CAP_MSMF`.
19. **Hardware Safety Verification**: Follow `docs\HARDWARE_SAFETY.md` before energizing any physical relay load.
20. **Complete System Testing**:
    - Run `scripts\run_windows.bat --simulate` to verify camera preview and CNN inference.
    - Connect Arduino UNO (with external load power OFF) and run `scripts\run_windows.bat --port COM3` to verify `PING -> ACK:PONG`, `STATUS`, and buzzer relay LED response.
