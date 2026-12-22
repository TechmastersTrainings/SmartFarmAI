# Troubleshooting Guide

## Camera Issues
- **Camera fails to open**: Close other apps using the webcam (Zoom, Teams, Photo Booth). Try `--camera 1` or `--camera 2`.
- **Windows camera black screen / slow open**: `src/detection/camera.py` prioritizes `CAP_DSHOW` then `CAP_MSMF`. Ensure Windows Camera Privacy settings allow desktop apps.
- **macOS camera permission denied**: Grant Terminal/IDE camera permission in **System Settings → Privacy & Security → Camera**.

## Serial / Arduino Issues
- **Port not found (`SERIAL_PORT=AUTO`)**: Check Device Manager (Windows) or `ls /dev/cu.*` (macOS). Install CH340 drivers if using an Arduino clone. Specify `--port COM3` manually.
- **`ERR:TIMEOUT` on first command**: Arduino UNO resets when serial opens. Wait `2.2s` (handled automatically by `ArduinoSerialClient.connect()`). Ensure baud rate is `9600`.
- **Soil sensor stuck at `~1022`**: Indicates open/disconnected YL-69 probe, corroded electrodes, or loose `A0` jumper. Firmware flags `SOIL_FAULT` and blocks irrigation until resolved.

## Model Issues
- **`Trained model not found`**: Download `elephant_detection.keras` from GitHub Releases and verify SHA-256 against `models/checksums.sha256`.
