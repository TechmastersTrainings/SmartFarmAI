# Software Test Report

## Executed & Passed (macOS Development Environment)
1. **Automated Regression Suite (`pytest -v` — `tests/test_smartfarm.py`)**: **10/10 passed**
   - `test_config_validation`: Config loading and invalid threshold/frame/buzzer bounds rejection.
   - `test_dataset_v1_preserved_and_split_clean`: Verified 1,251 V1 images preserved untouched.
   - `test_dataset_v2_integrity_and_split`: Verified 650 elephant + 601 non-elephant = 1,251 images with 0 cross-split SHA-256 leakage.
   - `test_serial_simulation_handshake_and_commands`: Verified `PING`, `VERSION`, `ARM_PUMP`, `DISARM_PUMP`, `STOP_PUMP`, `RESET_PUMP_LOCKOUT`, `GET_SENSORS`, `ELEPHANT_ALERT`, `CLEAR_ALERT`, `ERR:CMD_TOO_LONG`, `ERR:EMPTY_CMD`.
   - `test_serial_rejects_unrelated_async_and_handles_timeout`: Verified async telemetry stashing vs ACK correlation and timeout handling.
   - `test_serial_disconnect_does_not_crash`: Verified graceful disconnected handling.
   - `test_alert_confirmation_and_cooldown`: Verified 3-frame streak confirmation, cooldown suppression, and streak reset.
   - `test_camera_backends_non_empty`: Verified platform camera backends.
   - `test_model_loading_checksum_and_invalid_input`: Verified `elephant_detection.keras` loading, SHA-256 verification, input shape `(None, 256, 256, 3)`, preprocessing, and invalid input rejection.
   - `test_windows_scripts_and_firmware_compilation_artifacts`: Verified Windows `.bat` scripts, firmware sketches, and compile log.
2. **Arduino Firmware Compilation (`arduino-cli 1.6.1`, `arduino:avr:uno`)**: **3/3 sketches compiled with 0 errors** (`SmartFarmUNO.ino`, `I2CScanner.ino`, `LCDTest.ino`).
3. **CLI Single-Image Inference**: Verified `python -m src.main --image dataset_v2/elephant/elephant_0001.jpg --simulate`.

## Not Executed (Requires Windows / Physical Hardware)
- Windows `.bat` execution, Windows webcam (`CAP_DSHOW`/`CAP_MSMF`), and CH340 COM port testing.
- Physical Arduino UNO upload, YL-69 `~1022` soil sensor diagnosis, JHD 162A `0x27` LCD verification, physical relay load switching, and GSM module integration (`ENABLE_GSM_MODEM 0`).
