"""CNN wildlife classifier, consecutive-frame confirmation, and alert cooldown."""

import json
import time
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
import tensorflow as tf


@dataclass
class DetectionResult:
    label: str
    elephant_probability: float
    is_elephant_frame: bool
    consecutive_hits: int
    confirmed: bool
    alert_triggered: bool


class AlertStateTracker:
    """Tracks consecutive-frame confirmation and alert cooldown."""

    def __init__(
        self,
        threshold: float = 0.50,
        confirmation_frames: int = 3,
        cooldown_seconds: float = 30.0,
    ) -> None:
        self.threshold = threshold
        self.confirmation_frames = confirmation_frames
        self.cooldown_seconds = cooldown_seconds
        self.consecutive_hits = 0
        self._last_alert_time: float = -1e9

    def update(self, elephant_prob: float, now: float | None = None) -> tuple[bool, int, bool, bool]:
        """Update state with a new probability.

        Returns:
            (is_elephant_frame, consecutive_hits, confirmed, should_trigger_alert)
        """
        ts = time.monotonic() if now is None else now
        is_hit = elephant_prob >= self.threshold
        if is_hit:
            self.consecutive_hits += 1
        else:
            self.consecutive_hits = 0

        confirmed = self.consecutive_hits >= self.confirmation_frames
        should_alert = False
        if confirmed and (ts - self._last_alert_time) >= self.cooldown_seconds:
            should_alert = True
            self._last_alert_time = ts

        return is_hit, self.consecutive_hits, confirmed, should_alert


class ElephantDetector:
    """Loads the trained Keras CNN and classifies BGR OpenCV frames or RGB images."""

    def __init__(
        self,
        model_path: str | Path = "models/elephant_detection.keras",
        model_config_path: str | Path = "models/model_config.json",
        class_mapping_path: str | Path = "models/class_mapping.json",
        threshold: float | None = None,
    ) -> None:
        self.model_path = Path(model_path)
        if not self.model_path.exists():
            raise FileNotFoundError(
                f"Trained model not found at {self.model_path}. "
                "Train the model or download it per docs/WINDOWS_SETUP.md."
            )

        cfg = {}
        if Path(model_config_path).exists():
            cfg = json.loads(Path(model_config_path).read_text())

        self.input_height, self.input_width = cfg.get("input_shape", [256, 256, 3])[:2]
        self.rescale_factor = float(cfg.get("rescale_factor", 1.0 / 255.0))
        self.threshold = float(threshold if threshold is not None else cfg.get("default_threshold", 0.50))

        self.class_mapping = {"0": "non_elephant", "1": "elephant"}
        if Path(class_mapping_path).exists():
            self.class_mapping = json.loads(Path(class_mapping_path).read_text())

        self.model = tf.keras.models.load_model(self.model_path)

    def preprocess_bgr(self, frame_bgr: np.ndarray) -> np.ndarray:
        """Convert BGR frame to normalized RGB tensor matching training preprocessing."""
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        resized = cv2.resize(rgb, (self.input_width, self.input_height), interpolation=cv2.INTER_LINEAR)
        arr = resized.astype(np.float32) * self.rescale_factor
        return np.expand_dims(arr, axis=0)

    def predict_bgr(self, frame_bgr: np.ndarray) -> tuple[str, float]:
        """Return (label, elephant_probability) for a BGR OpenCV frame."""
        batch = self.preprocess_bgr(frame_bgr)
        prob = float(self.model.predict(batch, verbose=0)[0][0])
        label = self.class_mapping.get("1", "elephant") if prob >= self.threshold else self.class_mapping.get("0", "non_elephant")
        return label, prob

    def predict_image_file(self, image_path: str | Path) -> tuple[str, float]:
        """Load an image file via OpenCV and classify it."""
        frame = cv2.imread(str(image_path))
        if frame is None:
            raise ValueError(f"Could not read image file: {image_path}")
        return self.predict_bgr(frame)
