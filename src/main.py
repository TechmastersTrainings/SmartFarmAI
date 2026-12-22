"""Main entry point for SmartFarmAI real-time wildlife detection and Arduino control."""

import argparse
import signal
import sys
import time
from datetime import datetime
from pathlib import Path

import cv2

from src.communication.serial_protocol import ArduinoSerialClient
from src.detection.camera import CameraStream
from src.detection.detector import AlertStateTracker, ElephantDetector
from src.utilities.config import load_config
from src.utilities.logging_utils import EventLogger, setup_logger


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="SmartFarmAI: Real-time Wildlife Intrusion Detection & IoT Controller"
    )
    parser.add_argument("--config", default="config/default_config.json", help="Path to JSON config")
    parser.add_argument("--camera", type=int, default=None, help="Override camera index")
    parser.add_argument("--port", default=None, help="Override serial port (e.g. COM3, AUTO)")
    parser.add_argument("--simulate", action="store_true", help="Run without physical Arduino hardware")
    parser.add_argument("--image", default=None, help="Classify a single image file and exit")
    parser.add_argument("--headless", action="store_true", help="Run without GUI preview window")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    cfg = load_config(args.config)
    if args.camera is not None:
        cfg.camera_index = args.camera
    if args.port is not None:
        cfg.serial_port = args.port
    if args.simulate:
        cfg.simulation_mode = True
    cfg.validate()

    logger = setup_logger(cfg.log_dir)
    event_logger = EventLogger(cfg.log_dir)

    detector = ElephantDetector(
        model_path=cfg.model_path,
        model_config_path=cfg.model_config_path,
        class_mapping_path=cfg.class_mapping_path,
        threshold=cfg.detection_threshold,
    )

    if args.image:
        label, prob = detector.predict_image_file(args.image)
        logger.info("Image %s -> %s (elephant_prob=%.4f)", args.image, label, prob)
        print(f"RESULT: {label} (elephant_prob={prob:.4f})")
        return 0

    serial_client = ArduinoSerialClient(
        port=cfg.serial_port,
        baudrate=cfg.serial_baud,
        simulation=cfg.simulation_mode,
    )
    if serial_client.connect():
        logger.info("Serial connected: %s (PING -> %s)", serial_client.connected_port, serial_client.ping())
    else:
        logger.warning(
            "Arduino not detected on port=%s. Continuing detection-only (use --simulate to test alerts).",
            cfg.serial_port,
        )

    camera = CameraStream(camera_index=cfg.camera_index)
    if not camera.open():
        logger.error("Failed to open camera index %d", cfg.camera_index)
        serial_client.close()
        return 1

    tracker = AlertStateTracker(
        threshold=cfg.detection_threshold,
        confirmation_frames=cfg.confirmation_frames,
        cooldown_seconds=cfg.alert_cooldown_seconds,
    )

    stop_requested = False

    def _handle_sig(_signum, _frame):
        nonlocal stop_requested
        stop_requested = True

    signal.signal(signal.SIGINT, _handle_sig)
    signal.signal(signal.SIGTERM, _handle_sig)

    window_name = "SmartFarmAI - Wildlife Detection"
    if not args.headless:
        cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(window_name, 720, 540)

    logger.info("Starting live detection loop (threshold=%.2f, confirm=%d, cooldown=%.1fs)",
                cfg.detection_threshold, cfg.confirmation_frames, cfg.alert_cooldown_seconds)

    last_infer = 0.0
    last_label = "initializing"
    last_prob = 0.0
    consecutive_failures = 0

    try:
        while not stop_requested:
            frame = camera.read_frame()
            if frame is None:
                consecutive_failures += 1
                if consecutive_failures >= 10:
                    logger.error("Camera disconnected or stopped delivering frames.")
                    break
                time.sleep(0.1)
                continue
            consecutive_failures = 0

            now = time.monotonic()
            if (now - last_infer) >= cfg.frame_interval_seconds:
                last_infer = now
                last_label, last_prob = detector.predict_bgr(frame)
                is_hit, hits, confirmed, should_alert = tracker.update(last_prob, now=now)

                serial_resp = ""
                if should_alert:
                    logger.warning(
                        "ELEPHANT CONFIRMED (prob=%.2f%%, hits=%d) at %s",
                        last_prob * 100.0,
                        hits,
                        datetime.now().isoformat(timespec="seconds"),
                    )
                    if serial_client.is_connected:
                        serial_resp = serial_client.send_elephant_alert(cfg.buzzer_duration_seconds)
                        logger.info("Arduino alert response: %s", serial_resp)
                    event_logger.log_event(
                        "ALERT_TRIGGERED",
                        last_label,
                        last_prob,
                        hits,
                        True,
                        serial_resp,
                    )
                elif is_hit:
                    event_logger.log_event(
                        "DETECTION_FRAME",
                        last_label,
                        last_prob,
                        hits,
                        False,
                        "",
                    )

            for msg in serial_client.poll_messages():
                logger.info("Arduino async: %s", msg)

            if not args.headless:
                color = (0, 0, 255) if last_prob >= cfg.detection_threshold else (0, 200, 0)
                status_text = f"Class: {last_label.upper()} ({last_prob * 100:.1f}%)"
                meta_text = (
                    f"Hits: {tracker.consecutive_hits}/{cfg.confirmation_frames} | "
                    f"Serial: {serial_client.connected_port or 'DISCONNECTED'}"
                )
                cv2.putText(frame, status_text, (16, 36), cv2.FONT_HERSHEY_SIMPLEX, 0.85, color, 2)
                cv2.putText(frame, meta_text, (16, 68), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 2)
                cv2.putText(frame, "Classification only (no localization) | Q/ESC to quit",
                            (16, frame.shape[0] - 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)
                cv2.imshow(window_name, frame)
                key = cv2.waitKey(30) & 0xFF
                if key in (ord("q"), ord("Q"), 27):
                    break

    finally:
        if serial_client.is_connected:
            serial_client.clear_alert()
        serial_client.close()
        camera.close()
        if not args.headless:
            cv2.destroyAllWindows()
        logger.info("SmartFarmAI shutdown complete.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
