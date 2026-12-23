"""Expanded automated regression test suite for SmartFarmAI."""

import csv
import json
import sys
from pathlib import Path
from unittest.mock import MagicMock

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.communication.serial_protocol import ArduinoSerialClient, MAX_COMMAND_LENGTH
from src.detection.camera import get_preferred_backends
from src.detection.detector import AlertStateTracker, ElephantDetector, verify_model_checksum
from src.utilities.config import AppConfig, load_config


# ==================== CONFIGURATION TESTS ====================
def test_config_validation():
    cfg = load_config("config/default_config.json")
    assert cfg.serial_baud == 9600
    assert 0.0 < cfg.detection_threshold < 1.0
    assert cfg.confirmation_frames >= 1

    with pytest.raises(ValueError):
        AppConfig(detection_threshold=1.5).validate()
    with pytest.raises(ValueError):
        AppConfig(confirmation_frames=0).validate()
    with pytest.raises(ValueError):
        AppConfig(buzzer_duration_seconds=99).validate()


# ==================== DATASET TESTS ====================
def test_dataset_v1_preserved_and_split_clean():
    summary = json.loads(Path("reports/v1_baseline/dataset_validation_summary.json").read_text())
    assert summary["total_images"] == 1251
    assert summary["invalid_files"] == []
    assert summary["exact_or_near_duplicate_pairs"] == 0


def test_dataset_v2_integrity_and_split():
    summary_path = Path("reports/dataset_v2_validation_summary.json")
    split_path = Path("reports/dataset_v2_split.csv")
    if not summary_path.exists():
        pytest.skip("dataset_v2 not yet built")

    summary = json.loads(summary_path.read_text())
    assert summary["elephant_count"] == 650
    assert summary["non_elephant_count"] == 601
    assert summary["total_images"] == 1251

    by_split = {"train": set(), "val": set(), "test": set()}
    with open(split_path, newline="") as f:
        for row in csv.DictReader(f):
            by_split[row["split"]].add(row["sha256"])

    assert len(by_split["train"] & by_split["val"]) == 0
    assert len(by_split["train"] & by_split["test"]) == 0
    assert len(by_split["val"] & by_split["test"]) == 0


# ==================== SERIAL PROTOCOL & HANDSHAKE TESTS ====================
def test_serial_simulation_handshake_and_commands():
    client = ArduinoSerialClient(simulation=True)
    assert client.connect() is True
    assert client.connected_port == "SIMULATION"
    assert client.firmware_version == "SmartFarmUNO:1.1.0-SIM"

    assert client.ping() == "ACK:PONG"
    assert client.get_version().startswith("VERSION:SmartFarmUNO:")

    # Pump defaults to DISARMED on startup
    status = client.request_status()
    assert "ARMED=0" in status
    assert "PUMP=OFF" in status

    # Arm, disarm, emergency stop, lockout reset
    assert client.arm_pump() == "ACK:PUMP_ARMED"
    assert "ARMED=1" in client.request_status()
    assert client.disarm_pump() == "ACK:PUMP_DISARMED"
    assert "ARMED=0" in client.request_status()
    assert client.stop_pump() == "ACK:PUMP_STOPPED"
    assert client.reset_pump_lockout() == "ACK:LOCKOUT_CLEARED"

    # Sensors & alert
    assert client.get_sensors().startswith("SENSORS:T=")
    assert client.send_elephant_alert(5) == "ACK:ALERT_ON:5"
    assert "ALARM=ACTIVE" in client.request_status()
    assert client.clear_alert() == "ACK:ALERT_CLEARED"
    assert client.send_command("BAD_CMD").startswith("ERR:UNKNOWN_CMD:")
    assert client.send_command("X" * (MAX_COMMAND_LENGTH + 1)) == "ERR:CMD_TOO_LONG"
    assert client.send_command("") == "ERR:EMPTY_CMD"
    client.close()


def test_serial_rejects_unrelated_async_and_handles_timeout():
    from unittest.mock import PropertyMock

    client = ArduinoSerialClient(port="/dev/null", simulation=False)
    mock_ser = MagicMock()
    mock_ser.is_open = True
    # First line is unrelated async event, second line is actual ACK
    lines = [b"EVENT:BUZZER_TIMEOUT_OFF\n", b"ACK:PONG\n"]
    type(mock_ser).in_waiting = PropertyMock(side_effect=lambda: len(lines))
    mock_ser.readline.side_effect = lambda: lines.pop(0) if lines else b""
    client._ser = mock_ser

    resp = client.ping()
    assert resp == "ACK:PONG"
    assert "EVENT:BUZZER_TIMEOUT_OFF" in client.poll_messages()

    # Timeout when no matching response arrives
    assert client.send_command("PING", ack_timeout=0.05) == "ERR:TIMEOUT"


def test_serial_disconnect_does_not_crash():
    client = ArduinoSerialClient(port="/dev/null", simulation=False)
    assert client.send_command("PING") == "ERR:NOT_CONNECTED"
    assert client.poll_messages() == []


# ==================== DETECTION & CAMERA TESTS ====================
def test_alert_confirmation_and_cooldown():
    tracker = AlertStateTracker(threshold=0.5, confirmation_frames=3, cooldown_seconds=10.0)

    hit, n, conf, alert = tracker.update(0.8, now=1.0)
    assert hit and n == 1 and not conf and not alert

    hit, n, conf, alert = tracker.update(0.85, now=2.0)
    assert hit and n == 2 and not conf and not alert

    hit, n, conf, alert = tracker.update(0.9, now=3.0)
    assert hit and n == 3 and conf and alert

    # Cooldown suppresses repeated alerts
    hit, n, conf, alert = tracker.update(0.9, now=5.0)
    assert hit and n == 4 and conf and not alert

    # Non-elephant resets streak
    hit, n, conf, alert = tracker.update(0.1, now=6.0)
    assert not hit and n == 0 and not conf and not alert

    # After cooldown expires, 3 consecutive hits trigger again
    tracker.update(0.8, now=14.0)
    tracker.update(0.8, now=15.0)
    hit, n, conf, alert = tracker.update(0.8, now=16.0)
    assert conf and alert


def test_camera_backends_non_empty():
    backends = get_preferred_backends()
    assert len(backends) >= 1


# ==================== MODEL & CHECKSUM TESTS ====================
def test_model_loading_checksum_and_invalid_input(tmp_path):
    model_path = Path("models/elephant_detection.keras")
    if not model_path.exists():
        pytest.skip("Model not yet built")

    assert verify_model_checksum(model_path, Path("models/checksums.sha256")) is True

    bad_chk = tmp_path / "bad.sha256"
    bad_chk.write_text("0" * 64 + "  elephant_detection.keras\n")
    assert verify_model_checksum(model_path, bad_chk) is False

    detector = ElephantDetector(
        model_path=model_path,
        model_config_path="models/model_config.json",
        class_mapping_path="models/class_mapping.json",
        checksum_path="models/checksums.sha256",
    )

    dummy_bgr = np.zeros((480, 640, 3), dtype=np.uint8)
    tensor = detector.preprocess_bgr(dummy_bgr)
    assert tensor.shape == (1, 256, 256, 3)
    assert tensor.dtype == np.float32
    assert 0.0 <= float(tensor.min()) <= float(tensor.max()) <= 1.0

    label, prob = detector.predict_bgr(dummy_bgr)
    assert label in ("elephant", "non_elephant")
    assert 0.0 <= prob <= 1.0

    with pytest.raises(ValueError):
        detector.preprocess_bgr(np.zeros((10, 10), dtype=np.uint8))

    with pytest.raises(ValueError):
        detector.predict_image_file("nonexistent_image.jpg")


# ==================== FIRMWARE & WINDOWS PACKAGE TESTS ====================
def test_windows_scripts_and_firmware_compilation_artifacts():
    assert Path("scripts/setup_windows.bat").exists()
    assert Path("scripts/run_windows.bat").exists()
    assert Path("firmware/SmartFarmUNO/SmartFarmUNO.ino").exists()
    assert Path("firmware/diagnostics/I2CScanner/I2CScanner.ino").exists()
    assert Path("firmware/diagnostics/LCDTest/LCDTest.ino").exists()
    log_path = Path("reports/firmware_compile_log.txt")
    if log_path.exists():
        log_txt = log_path.read_text()
        assert "Sketch uses" in log_txt
