"""
1-Hour Session Manager
========================
Manages the full monitoring session lifecycle:
  - Session start/stop
  - 1-hour timer
  - Periodic stability test  (every 15 min)
  - Random password test     (every 10–20 min)
  - Test event history
"""
import time
import random
from dataclasses import dataclass
from enum import Enum


SESSION_DURATION      = 3600   # 1 hour
STABILITY_INTERVAL    = 900    # 15 min
PASSWORD_MIN_INTERVAL = 600    # 10 min
PASSWORD_MAX_INTERVAL = 1200   # 20 min


class TestType(Enum):
    STABILITY = "stability"
    PASSWORD  = "password"


@dataclass
class TestEvent:
    test_type: TestType
    triggered_at: float
    result: str       = "PENDING"   # PENDING | PASS | FAIL
    completed_at: float = 0.0


class SessionManager:
    def __init__(self):
        self._start: float             = 0.0
        self._active: bool             = False
        self._history: list[TestEvent] = []

        self._next_stability: float = 0.0
        self._next_password:  float = 0.0

        # Flags for main loop to act on
        self.stability_test_due: bool = False
        self.password_test_due:  bool = False

        # Persistent results
        self.stability_passed: bool       = True
        self.password_passed:  bool | None = None   # None = not yet tested

    # ------------------------------------------------------------------ #
    def start(self):
        self._start  = time.time()
        self._active = True
        self._history.clear()

        self._next_stability = self._start + STABILITY_INTERVAL
        self._next_password  = self._start + random.uniform(
            PASSWORD_MIN_INTERVAL, PASSWORD_MAX_INTERVAL
        )
        self.stability_test_due = False
        self.password_test_due  = False
        self.stability_passed   = True
        self.password_passed    = None

    def stop(self):
        self._active = False

    def is_active(self) -> bool:
        return self._active

    # ------------------------------------------------------------------ #
    def tick(self) -> dict:
        """
        Call every loop cycle.
        Returns a dict with keys:
          session_expired, elapsed, remaining,
          trigger_stability, trigger_password
        """
        if not self._active:
            return {}

        now     = time.time()
        elapsed = now - self._start
        out: dict = {"elapsed": elapsed, "remaining": max(0.0, SESSION_DURATION - elapsed)}

        if elapsed >= SESSION_DURATION:
            out["session_expired"] = True
            self._active = False
            return out

        # Stability test due?
        if now >= self._next_stability and not self.stability_test_due:
            self.stability_test_due = True
            out["trigger_stability"] = True
            self._history.append(TestEvent(TestType.STABILITY, now))

        # Password test due?
        if now >= self._next_password and not self.password_test_due:
            self.password_test_due = True
            out["trigger_password"] = True
            self._history.append(TestEvent(TestType.PASSWORD, now))

        return out

    # ------------------------------------------------------------------ #
    def record_stability(self, passed: bool):
        self.stability_passed   = passed
        self.stability_test_due = False
        self._next_stability    = time.time() + STABILITY_INTERVAL
        self._close_last(TestType.STABILITY, passed)

    def record_password(self, passed: bool):
        self.password_passed   = passed
        self.password_test_due = False
        self._next_password    = time.time() + random.uniform(
            PASSWORD_MIN_INTERVAL, PASSWORD_MAX_INTERVAL
        )
        self._close_last(TestType.PASSWORD, passed)

    def _close_last(self, t: TestType, passed: bool):
        for ev in reversed(self._history):
            if ev.test_type == t and ev.result == "PENDING":
                ev.result       = "PASS" if passed else "FAIL"
                ev.completed_at = time.time()
                return

    # ------------------------------------------------------------------ #
    def elapsed(self) -> float:
        return (time.time() - self._start) if self._active else 0.0

    def elapsed_str(self) -> str:
        return _fmt_sec(self.elapsed())

    def remaining_str(self) -> str:
        r = max(0.0, SESSION_DURATION - self.elapsed())
        return _fmt_sec(r)

    def next_stability_in(self) -> float:
        return max(0.0, self._next_stability - time.time())

    def next_password_in(self) -> float:
        return max(0.0, self._next_password - time.time())

    def history(self) -> list[TestEvent]:
        return list(self._history)


def _fmt_sec(s: float) -> str:
    s = int(s)
    return f"{s // 3600:02d}:{(s % 3600) // 60:02d}:{s % 60:02d}"
