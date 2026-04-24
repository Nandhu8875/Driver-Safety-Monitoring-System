"""Camera capture module — tries multiple backends to find what works."""
import cv2
import time


# Backends to try in order of preference
_BACKENDS = [
    cv2.CAP_MSMF,    # Windows Media Foundation — most reliable on Win10/11
    cv2.CAP_DSHOW,   # DirectShow
    cv2.CAP_ANY,     # OpenCV auto-select
]


def _open_camera(source: int) -> cv2.VideoCapture | None:
    """Try each backend until we get real (non-black) frames."""
    for backend in _BACKENDS:
        cap = cv2.VideoCapture(source, backend)
        if not cap.isOpened():
            continue
        # Warm-up: read up to 15 frames looking for a real image
        for _ in range(15):
            ret, frame = cap.read()
            if ret and frame is not None and frame.sum() > 0:
                return cap   # success
        cap.release()
    return None


class Camera:
    def __init__(self, source: int = 0):
        self.source = source
        self.cap: cv2.VideoCapture | None = None
        self._width  = 640
        self._height = 480

    def start(self) -> bool:
        self.cap = _open_camera(self.source)
        if self.cap is None:
            # Last resort — try source indices 1 and 2
            for alt in [1, 2]:
                self.cap = _open_camera(alt)
                if self.cap:
                    print(f"[Camera] Using camera index {alt} instead of {self.source}")
                    break
        if self.cap is None:
            return False
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH,  self._width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self._height)
        self.cap.set(cv2.CAP_PROP_FPS, 30)
        return True

    def get_frame(self):
        if self.cap and self.cap.isOpened():
            ret, frame = self.cap.read()
            if ret and frame is not None:
                return frame
        return None

    def get_resolution(self):
        if self.cap and self.cap.isOpened():
            w = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            h = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            return w, h
        return self._width, self._height

    def release(self):
        if self.cap:
            self.cap.release()
            self.cap = None

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, *args):
        self.release()
