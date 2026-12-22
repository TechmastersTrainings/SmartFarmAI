"""Cross-platform OpenCV camera capture with graceful disconnection handling."""

import platform
import time
from typing import Optional

import cv2
import numpy as np


def get_preferred_backends() -> list[int]:
    """Return platform-appropriate OpenCV VideoCapture backends in priority order."""
    sys_name = platform.system()
    if sys_name == "Darwin":
        return [cv2.CAP_AVFOUNDATION, cv2.CAP_ANY]
    if sys_name == "Windows":
        return [cv2.CAP_DSHOW, cv2.CAP_MSMF, cv2.CAP_ANY]
    return [cv2.CAP_V4L2, cv2.CAP_ANY]


class CameraStream:
    """Managed OpenCV VideoCapture with warmup and reconnection support."""

    def __init__(self, camera_index: int = 0, width: int = 640, height: int = 480) -> None:
        self.camera_index = camera_index
        self.width = width
        self.height = height
        self.cap: Optional[cv2.VideoCapture] = None
        self.backend_used: Optional[int] = None

    def open(self) -> bool:
        for backend in get_preferred_backends():
            cap = cv2.VideoCapture(self.camera_index, backend)
            if cap.isOpened():
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
                time.sleep(0.5)
                self.cap = cap
                self.backend_used = backend
                return True
            cap.release()
        return False

    def read_frame(self) -> Optional[np.ndarray]:
        if self.cap is None or not self.cap.isOpened():
            return None
        ok, frame = self.cap.read()
        if not ok or frame is None:
            return None
        return frame

    def close(self) -> None:
        if self.cap is not None:
            self.cap.release()
            self.cap = None
