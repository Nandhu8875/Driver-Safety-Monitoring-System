"""
Camera + Behaviour Detection Test
==================================
Quick standalone test — no GUI, no BAC, no password.
Just opens webcam and shows:
  - Live feed with face mesh overlay
  - Behaviour score, EAR, tilt, blink rate on screen

Press Q to quit.
"""

import cv2
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

from modules.camera import Camera
from modules.behaviour import BehaviourDetector


def main():
    print("=" * 50)
    print("  CAMERA + BEHAVIOUR DETECTION TEST")
    print("  Press Q in the video window to quit")
    print("=" * 50)

    cam = Camera(source=0)
    detector = BehaviourDetector()

    if not cam.start():
        print("\n[ERROR] Cannot open webcam!")
        print("  → Make sure your webcam is connected.")
        print("  → Try a different camera index: Camera(source=1)")
        return

    print(f"\n[OK] Webcam opened: {cam.get_resolution()}")
    print("[OK] MediaPipe loaded — starting detection...\n")

    while True:
        frame = cam.get_frame()
        if frame is None:
            print("[WARNING] Empty frame — retrying...")
            continue

        # Run behaviour detection
        result, annotated = detector.process_frame(frame)

        # Score bar at bottom
        h, w = annotated.shape[:2]
        bar_color = (0, 230, 118) if result.score >= 70 else \
                    (0, 200, 255) if result.score >= 50 else \
                    (60, 60, 255)

        bar_width = int((result.score / 100) * w)
        cv2.rectangle(annotated, (0, h - 20), (bar_width, h), bar_color, -1)
        cv2.rectangle(annotated, (0, h - 20), (w, h), (40, 40, 40), 1)
        cv2.putText(annotated, f"Score: {result.score}",
                    (w // 2 - 40, h - 4),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1)

        # Status badge top-right
        badge_text = f"  {result.flag}  "
        badge_bg = (0, 120, 60) if result.flag == "NORMAL" else \
                   (0, 120, 180) if result.flag == "WARNING" else \
                   (0, 0, 180)
        (bw, bh), _ = cv2.getTextSize(badge_text, cv2.FONT_HERSHEY_SIMPLEX, 0.7, 2)
        bx = w - bw - 12
        cv2.rectangle(annotated, (bx - 4, 6), (bx + bw + 4, 6 + bh + 8), badge_bg, -1)
        cv2.putText(annotated, badge_text, (bx, 6 + bh + 2),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)

        cv2.imshow("Driver Safety — Camera Test  [Q to quit]", annotated)

        # Print to console every 30 frames
        if not hasattr(main, '_n'):
            main._n = 0
        main._n += 1
        if main._n % 30 == 0:
            print(f"Score: {result.score:3d}  |  Flag: {result.flag:<8s}  |  "
                  f"EAR: {result.ear:.3f}  |  Tilt: {result.tilt_angle:+.1f}°  |  "
                  f"Blinks: {result.blink_rate:.1f}/min  |  "
                  f"PERCLOS: {result.perclos*100:.1f}%")

        if cv2.waitKey(1) & 0xFF == ord('q'):
            print("\n[Quit] Test ended by user.")
            break

    detector.close()
    cam.release()
    cv2.destroyAllWindows()
    print("Camera test complete.")


if __name__ == "__main__":
    main()
