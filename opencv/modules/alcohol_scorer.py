"""
Multi-Factor Alcohol Scorer (0–9)
==================================
Scores 6 behavioral indicators from camera + BAC data:

Factor                  Source              Max
──────────────────────────────────────────────
1. Slurred speech proxy  BAC level           +2
2. Unsteady posture      Head tilt + PERCLOS +2
3. Delayed reaction      Consecutive closure +2
4. Red eyes              EAR + BAC           +1
5. Mood/aggression       BAC estimate        +1
6. Random limb movement  Tilt variability    +1
──────────────────────────────────────────────
Total                                         9
"""
import math
from collections import deque
from dataclasses import dataclass


@dataclass
class AlcoholBreakdown:
    speech_proxy: int = 0       # 0–2
    unsteady_posture: int = 0   # 0–2
    delayed_reaction: int = 0   # 0–2
    red_eyes: int = 0           # 0–1
    mood_signs: int = 0         # 0–1
    limb_movement: int = 0      # 0–1

    @property
    def total(self) -> int:
        return (self.speech_proxy + self.unsteady_posture +
                self.delayed_reaction + self.red_eyes +
                self.mood_signs + self.limb_movement)

    @property
    def label(self) -> str:
        t = self.total
        if t <= 1:  return "SOBER"
        if t <= 3:  return "BORDERLINE"
        if t <= 5:  return "IMPAIRED"
        if t <= 7:  return "INTOXICATED"
        return "SEVERELY INTOXICATED"

    def as_dict(self) -> dict:
        return {
            "speech_proxy"    : (self.speech_proxy,    2),
            "unsteady_posture": (self.unsteady_posture, 2),
            "delayed_reaction": (self.delayed_reaction, 2),
            "red_eyes"        : (self.red_eyes,         1),
            "mood_signs"      : (self.mood_signs,       1),
            "limb_movement"   : (self.limb_movement,    1),
        }


class AlcoholScorer:
    TILT_WINDOW = 40  # frames for variability window

    def __init__(self):
        self._tilt_history: deque = deque(maxlen=self.TILT_WINDOW)

    # ------------------------------------------------------------------ #
    def compute(self, bac: float, behaviour_result) -> AlcoholBreakdown:
        bd = AlcoholBreakdown()

        # 1. Speech proxy — BAC threshold model
        if bac >= 0.07:
            bd.speech_proxy = 2
        elif bac >= 0.04:
            bd.speech_proxy = 1

        # 2. Unsteady posture — head tilt + eye closure
        tilt    = abs(behaviour_result.tilt_angle)
        perclos = behaviour_result.perclos
        if tilt > 22 or perclos > 0.28:
            bd.unsteady_posture = 2
        elif tilt > 12 or perclos > 0.12:
            bd.unsteady_posture = 1

        # 3. Delayed reaction — consecutive eye-closed frames
        cc = behaviour_result.consecutive_closed
        if cc >= 25:
            bd.delayed_reaction = 2
        elif cc >= 12:
            bd.delayed_reaction = 1

        # 4. Red eyes — low EAR (squinting) + elevated BAC
        if behaviour_result.ear < 0.23 and bac > 0.04:
            bd.red_eyes = 1

        # 5. Mood / aggression indicator — BAC estimate
        if bac >= 0.06:
            bd.mood_signs = 1

        # 6. Random limb movement — standard deviation of head tilt
        self._tilt_history.append(behaviour_result.tilt_angle)
        if len(self._tilt_history) >= 15:
            vals  = list(self._tilt_history)
            mean  = sum(vals) / len(vals)
            std   = math.sqrt(sum((x - mean) ** 2 for x in vals) / len(vals))
            if std > 8.0:
                bd.limb_movement = 1

        return bd
