"""
Camera Diagnostic Tool
Tries every camera index and backend to find what works.
"""
import cv2
import sys

print("=" * 55)
print("  CAMERA DIAGNOSTIC")
print("=" * 55)
print(f"  OpenCV version: {cv2.__version__}")
print()

BACKENDS = [
    ("Default",   cv2.CAP_ANY),
    ("DSHOW",     cv2.CAP_DSHOW),
    ("MSMF",      cv2.CAP_MSMF),
]

found = []

for cam_idx in range(4):
    for name, backend in BACKENDS:
        cap = cv2.VideoCapture(cam_idx, backend)
        if not cap.isOpened():
            print(f"  [✗] Index {cam_idx} | {name:<8} → Failed to open")
            cap.release()
            continue

        # Try to grab a real frame
        ok = False
        for _ in range(10):   # warm-up frames
            ret, frame = cap.read()
            if ret and frame is not None and frame.sum() > 0:
                ok = True
                break

        w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        fps = cap.get(cv2.CAP_PROP_FPS)

        if ok:
            print(f"  [✓] Index {cam_idx} | {name:<8} → {w}x{h} @ {fps:.0f}fps  ← WORKS!")
            found.append((cam_idx, backend, name, cap))
        else:
            print(f"  [✗] Index {cam_idx} | {name:<8} → Opened but BLACK frame")
            cap.release()

print()

if not found:
    print("  ❌  No working camera found.")
    print("  → Check Device Manager → Cameras")
    print("  → Make sure no other app (Teams, Zoom) is using it")
    sys.exit(1)

# Use the first working combo
cam_idx, backend, bname, cap = found[0]
print(f"  ✅  Using: Index={cam_idx}, Backend={bname}")
print()
print("  Showing live feed — press Q to quit")
print()

while True:
    ret, frame = cap.read()
    if not ret or frame is None:
        print("  [!] Frame read failed — retrying…")
        continue

    cv2.imshow(f"Camera OK — Index {cam_idx} [{bname}]  |  Q to quit", frame)
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()
print("  Done.")
