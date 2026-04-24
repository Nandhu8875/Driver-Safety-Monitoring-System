"""
Simulated Vehicle Monitor
==========================
Simulates speed (km/h) and driving control quality.
Speed can be set manually (GUI slider) or auto-varied.
Control quality is determined by speed variance (simulates
smooth vs jerky driving).

Zones:
  LOW    0–30 km/h
  MEDIUM 31–60 km/h
  HIGH   61+ km/h
"""
import random
import time
from collections import deque
from dataclasses import dataclass


@dataclass
class VehicleState:
    speed: float              = 0.0
    speed_zone: str           = "LOW"
    is_controlled: bool       = True
    control_score: float      = 1.0   # 0.0–1.0 (1 = perfectly smooth)
    acceleration: float       = 0.0
    steering_stability: float = 1.0

    @property
    def control_label(self) -> str:
        return "CONTROLLED" if self.is_controlled else "UNCONTROLLED"

    @property
    def zone_color(self) -> str:
        return {"LOW": "#3FB950", "MEDIUM": "#D29922", "HIGH": "#F85149"}.get(
            self.speed_zone, "#90CAF9"
        )


class VehicleMonitor:
    HISTORY = 25   # samples for variance calculation

    def __init__(self):
        self._speed: float         = 0.0
        self._speed_history        = deque(maxlen=self.HISTORY)
        self._simulate_bad: bool   = False
        self._manual: bool         = False

    # ------------------------------------------------------------------ #
    def set_speed(self, kmh: float):
        self._speed  = max(0.0, min(200.0, float(kmh)))
        self._manual = True

    def get_speed(self) -> float:
        return self._speed

    def set_bad_driving(self, enabled: bool):
        """Toggle simulated uncontrolled driving (jerky inputs)."""
        self._simulate_bad = enabled

    # ------------------------------------------------------------------ #
    def update(self) -> VehicleState:
        # Apply realistic noise
        noise = random.gauss(0, 7 if self._simulate_bad else 0.8)
        current = max(0.0, self._speed + noise)
        self._speed_history.append(current)

        # Speed zone
        s = self._speed
        zone = "HIGH" if s > 60 else ("MEDIUM" if s > 30 else "LOW")

        # Control quality — variance of recent speeds
        if len(self._speed_history) >= 6:
            vals    = list(self._speed_history)
            mean    = sum(vals) / len(vals)
            std     = (sum((x - mean) ** 2 for x in vals) / len(vals)) ** 0.5
            ctrl    = max(0.0, min(1.0, 1.0 - std / 12.0))
        else:
            ctrl = 1.0

        is_ctrl = (ctrl > 0.55) and not self._simulate_bad

        # Acceleration
        accel = 0.0
        if len(self._speed_history) >= 2:
            h = list(self._speed_history)
            accel = h[-1] - h[-2]

        return VehicleState(
            speed             = round(current, 1),
            speed_zone        = zone,
            is_controlled     = is_ctrl,
            control_score     = round(ctrl, 3),
            acceleration      = round(accel, 2),
            steering_stability= round(ctrl, 3),
        )
