import cv2
import time

camera = cv2.VideoCapture(0, cv2.CAP_AVFOUNDATION)

if not camera.isOpened():
    print("ERROR: Camera initialization failed")
    exit(1)

print("CAMERA CONNECTED SUCCESSFULLY")

try:
    camera.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)

    time.sleep(2)

    cv2.namedWindow("Smart Farm Camera", cv2.WINDOW_NORMAL)
    cv2.resizeWindow("Smart Farm Camera", 640, 480)
    cv2.moveWindow("Smart Farm Camera", 100, 100)

    print("Waiting for camera frames...")

    first_frame = True

    while True:
        success, frame = camera.read()

        if not success or frame is None:
            print("ERROR: Frame capture failed")
            break

        if first_frame:
            print("FIRST FRAME CAPTURED SUCCESSFULLY")
            first_frame = False

        cv2.putText(
            frame,
            "SMART FARM - CAMERA TEST",
            (20, 35),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (0, 255, 0),
            2
        )

        cv2.imshow("Smart Farm Camera", frame)

        key = cv2.waitKey(30) & 0xFF

        if key in (ord("q"), ord("Q"), 27):
            break

except KeyboardInterrupt:
    print("Camera test stopped")

finally:
    camera.release()
    cv2.destroyAllWindows()
    print("CAMERA DISCONNECTED")
