"""Configuration loader and validator for SmartFarmAI."""

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass
class AppConfig:
    camera_index: int = 0
    detection_threshold: float = 0.50
    confirmation_frames: int = 3
    alert_cooldown_seconds: float = 30.0
    frame_interval_seconds: float = 0.5
    serial_port: str = "AUTO"
    serial_baud: int = 9600
    simulation_mode: bool = False
    buzzer_duration_seconds: int = 5
    sms_cooldown_seconds: int = 60
    model_path: str = "models/elephant_detection.keras"
    model_config_path: str = "models/model_config.json"
    class_mapping_path: str = "models/class_mapping.json"
    log_dir: str = "logs"

    def validate(self) -> None:
        if self.camera_index < 0:
            raise ValueError("camera_index must be >= 0")
        if not (0.0 < self.detection_threshold < 1.0):
            raise ValueError("detection_threshold must be between 0 and 1")
        if self.confirmation_frames < 1:
            raise ValueError("confirmation_frames must be >= 1")
        if self.alert_cooldown_seconds < 0:
            raise ValueError("alert_cooldown_seconds must be >= 0")
        if self.frame_interval_seconds < 0:
            raise ValueError("frame_interval_seconds must be >= 0")
        if self.serial_baud <= 0:
            raise ValueError("serial_baud must be > 0")
        if not (1 <= self.buzzer_duration_seconds <= 30):
            raise ValueError("buzzer_duration_seconds must be between 1 and 30")


def _parse_bool(val: str) -> bool:
    return val.strip().lower() in {"1", "true", "yes", "on"}


def load_config(config_path: str | Path = "config/default_config.json") -> AppConfig:
    """Load configuration from JSON file, then apply .env / environment overrides."""
    # Load .env if python-dotenv is installed
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass

    data: dict[str, Any] = {}
    path = Path(config_path)
    if path.exists():
        data = json.loads(path.read_text())

    cfg = AppConfig(**{k: v for k, v in data.items() if hasattr(AppConfig, k)})

    env_map = {
        "CAMERA_INDEX": ("camera_index", int),
        "DETECTION_THRESHOLD": ("detection_threshold", float),
        "CONFIRMATION_FRAMES": ("confirmation_frames", int),
        "ALERT_COOLDOWN_SECONDS": ("alert_cooldown_seconds", float),
        "FRAME_INTERVAL_SECONDS": ("frame_interval_seconds", float),
        "SERIAL_PORT": ("serial_port", str),
        "SERIAL_BAUD": ("serial_baud", int),
        "SIMULATION_MODE": ("simulation_mode", _parse_bool),
        "BUZZER_DURATION_SECONDS": ("buzzer_duration_seconds", int),
        "SMS_COOLDOWN_SECONDS": ("sms_cooldown_seconds", int),
        "MODEL_PATH": ("model_path", str),
    }

    for env_key, (attr, caster) in env_map.items():
        raw = os.getenv(env_key)
        if raw is not None and raw != "":
            setattr(cfg, attr, caster(raw))

    cfg.validate()
    return cfg
