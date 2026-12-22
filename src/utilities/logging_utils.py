"""Structured event and runtime logging utilities."""

import csv
import logging
from datetime import datetime, timezone
from pathlib import Path


def setup_logger(log_dir: str | Path = "logs", name: str = "smartfarm") -> logging.Logger:
    Path(log_dir).mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    logger.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")

    ch = logging.StreamHandler()
    ch.setFormatter(fmt)
    logger.addHandler(ch)

    fh = logging.FileHandler(Path(log_dir) / "smartfarm.log", encoding="utf-8")
    fh.setFormatter(fmt)
    logger.addHandler(fh)
    return logger


class EventLogger:
    """Append-only CSV event logger for wildlife detections and hardware alerts."""

    HEADER = [
        "timestamp_iso",
        "event_type",
        "label",
        "confidence",
        "consecutive_hits",
        "alert_triggered",
        "serial_response",
    ]

    def __init__(self, log_dir: str | Path = "logs") -> None:
        self.log_path = Path(log_dir) / "detection_events.csv"
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        if not self.log_path.exists():
            with open(self.log_path, "w", newline="", encoding="utf-8") as f:
                csv.writer(f).writerow(self.HEADER)

    def log_event(
        self,
        event_type: str,
        label: str,
        confidence: float,
        consecutive_hits: int,
        alert_triggered: bool,
        serial_response: str = "",
    ) -> None:
        ts = datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")
        with open(self.log_path, "a", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow([
                ts,
                event_type,
                label,
                f"{confidence:.4f}",
                consecutive_hits,
                str(alert_triggered),
                serial_response,
            ])
