"""Automated software test suite for SmartFarmAI."""

import csv
import json
import sys
import time
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.communication.serial_protocol import ArduinoSerialClient
from src.detection.camera import get_preferred_backends
from src.detection.detector import AlertStateTracker, ElephantDetector
from src.utilities.config import AppConfig, load_config


def test_config_validation():
    cfg = load_config("config/default_config.json")
    assert cfg.serial_baud == 9600
    assert 0.0 < cfg.detection_threshold < 1.0
    assert cfg.confirmation_frames >= 1

    bad = AppConfig(detection_threshold=1.5)
    with pytest.raises(ValueError):
        bad.validate()


def test_dataset_integrity_and_split():
    summary_path = Path("reports/dataset_validation_summary.json")
    split_path = Path("reports/dataset_split.csv")
    assert summary_path.exists()
    assert split_path.exists()

    summary = json.loads(summary_path.read_text())
    assert summary["total_images"] == 1251
    assert summary["invalid_files"] == []
    assert summary["exact_or_near_duplicate_pairs"] == 0

    by_split = {"train": set(), "val": set(), "test": set()}
    with open(split_path, newline="") as f:
        for row in csv.DictReader(f):
            by_split[row["split"]].add(row["sha256"])

    # Ensure zero overlap across train/val/test
    assert len(by_split["train"] & by_split["val"]) == 0
    assert len(by_split["train"] & by_split["test"]) == 0
    assert len(by_split["val"] & by_split["test"]) == 0


def test_serial_simulation_protocol():
    client = ArduinoSerialClient(simulation=True)
    assert client.connect() is True
    assert client.connected_port == "SIMULATION"

    assert client.ping() == "ACK:PONG"
    status = client.request_status()
    assert status.startswith("STATUS:T=")
    assert "PUMP=OFF" in status

    ack = client.send_elephant_alert(5)
    assert ack == "ACK:ALERT_ON:5"
    status_active = client.request_status()
    assert "BUZZER=ON" in status_active
    assert "ALARM=ACTIVE" in status_active

    assert client.clear_alert() == "ACK:ALERT_CLEARED"
    assert client.reset_pump_lockout() == "ACK:LOCKOUT_CLEARED"
    assert client.send_command("INVALID_CMD").startswith("ERR:UNKNOWN_CMD:")
    client.close()


def test_alert_confirmation_and_cooldown():
    tracker = AlertStateTracker(threshold=0.5, confirmation_frames=3, cooldown_seconds=10.0)

    # First two hits should not confirm
    hit, n, conf, alert = tracker.update(0.8, now=1.0)
    assert hit and n == 1 and not conf and not alert

    hit, n, conf, alert = tracker.update(0.85, now=2.0)
    assert hit and n == 2 and not conf and not alert

    # Third consecutive hit confirms and triggers alert
    hit, n, conf, alert = tracker.update(0.9, now=3.0)
    assert hit and n == 3 and conf and alert

    # Fourth hit within cooldown confirms but does NOT re-trigger alert
    hit, n, conf, alert = tracker.update(0.9, now=5.0)
    assert hit and n == 4 and conf and not alert

    # Non-elephant resets consecutive count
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


def test_model_loading_and_classification():
    model_path = Path("models/elephant_detection.keras")
    if not model_path.exists():
        pytest.skip("Model not yet trained")

    detector = ElephantDetector(
        model_path=model_path,
        model_config_path="models/model_config.json",
        class_mapping_path="models/class_mapping.json",
    )

    sample_elephant = sorted(Path("dataset/elephant").glob("*.jpg"))[0]
    label, prob = detector.predict_image_file(sample_elephant)
    assert label in ("elephant", "non_elephant")
    assert 0.0 <= prob <= 1.0

    # Verify preprocessing produces (1, 256, 256, 3) float32 in [0, 1]
    dummy_bgr = np.zeros((480, 640, 3), dtype=np.uint8)
    tensor = detector.preprocess_bgr(dummy_bgr)
    assert tensor.shape == (1, 256, 256, 3)
    assert tensor.dtype == np.float32
    assert float(tensor.min()) >= 0.0 and float(tensor.max()) <= 1.0


def test_windows_scripts_and_firmware_exist():
    assert Path("scripts/setup_windows.bat").exists()
    assert Path("scripts/run_windows.bat").exists()
    ino = Path("firmware/SmartFarmUNO/SmartFarmUNO.ino").read_text()
    assert "#define PIN_DHT11       2" in ino
    assert "#define PIN_LDR_DIGITAL 3" in ino
    assert "#define PIN_PUMP_RELAY  5" in ino
    assert "#define PIN_BUZZER_RELAY 6" in ino
    assert "#define PIN_SOIL_ANALOG A0" in ino
    assert "0x27" in ino
    assert "Serial.begin(9600)" in ino
