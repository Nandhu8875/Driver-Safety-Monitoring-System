"""
Combined Risk Engine — Phase 6 Scoring
========================================
Inputs:
  alcohol_score       0–9   (AlcoholScorer)
  stability_passed    bool  (+3 if fail)
  password_passed     bool  (+3 if fail, None = untested)
  vehicle_controlled  bool  (+3 if uncontrolled)

Risk Score formula:
  risk_score = alcohol_score + stability_pts + password_pts + vehicle_pts

Risk Levels:
  0–3   NORMAL   → Allow normal operation
  4–6   ALERT    → Reduce speed, warn driver
  7–9   HIGH     → Restrict controls, intervene
  10+   CRITICAL → Disable controls, notify authority
"""
from dataclasses import dataclass, field
import time


# ── Risk thresholds ────────────────────────────────────────────────────
RISK_LEVELS = [
    (10, 999, "CRITICAL"),
    (7,   9,  "HIGH"),
    (4,   6,  "ALERT"),
    (0,   3,  "NORMAL"),
]

LEVEL_COLORS = {
    "NORMAL"  : ("#3FB950", "#0D2818"),
    "ALERT"   : ("#D29922", "#2A1F00"),
    "HIGH"    : ("#F85149", "#2D0F0D"),
    "CRITICAL": ("#FF1744", "#1a0000"),
}

# ── Speed-zone action matrix ───────────────────────────────────────────
ACTIONS_MAP: dict[tuple, list] = {
    ("NORMAL",   "LOW"):    [],
    ("NORMAL",   "MEDIUM"): [],
    ("NORMAL",   "HIGH"):   [],
    ("ALERT",    "LOW"):    ["Log behaviour", "Driver warning"],
    ("ALERT",    "MEDIUM"): ["Restrict controls", "Driver warning", "Log behaviour"],
    ("ALERT",    "HIGH"):   ["Reduce speed to 60", "Driver warning", "Log behaviour"],
    ("HIGH",     "LOW"):    ["Lock controls", "Driver alert", "Log incident"],
    ("HIGH",     "MEDIUM"): ["Restrict controls", "Reduce speed", "Driver alert", "Log incident"],
    ("HIGH",     "HIGH"):   ["Immediate intervention", "Reduce speed", "Log + notify authority"],
    ("CRITICAL", "LOW"):    ["Disable controls", "Notify authority", "Log critical incident"],
    ("CRITICAL", "MEDIUM"): ["Disable controls", "Reduce speed", "Notify authority"],
    ("CRITICAL", "HIGH"):   ["EMERGENCY STOP", "Disable controls", "Notify authority"],
}

INTERVENTION_MSG: dict[tuple, str] = {
    ("NORMAL",   "LOW"):    "✅ Normal operation — monitoring only",
    ("NORMAL",   "MEDIUM"): "✅ Normal operation — monitoring only",
    ("NORMAL",   "HIGH"):   "✅ Normal operation — maintain safe speed",
    ("ALERT",    "LOW"):    "⚠  Alert: Driver warned — behaviour logged",
    ("ALERT",    "MEDIUM"): "⚠  Alert: Controls restricted — reduce speed",
    ("ALERT",    "HIGH"):   "⚠  Alert: Reduce to 60 km/h — driver warned",
    ("HIGH",     "LOW"):    "🔴 High Risk: Controls locked — authority alerted",
    ("HIGH",     "MEDIUM"): "🔴 High Risk: Restrict controls — reduce speed — notify authority",
    ("HIGH",     "HIGH"):   "🔴 High Risk: IMMEDIATE INTERVENTION — reduce speed",
    ("CRITICAL", "LOW"):    "🚫 CRITICAL: Controls DISABLED — authority NOTIFIED",
    ("CRITICAL", "MEDIUM"): "🚫 CRITICAL: Controls DISABLED — reduce speed — authority NOTIFIED",
    ("CRITICAL", "HIGH"):   "🚫 CRITICAL: EMERGENCY STOP — authority NOTIFIED",
}


# ── Speed zone → max allowed speed ────────────────────────────────────
SPEED_LIMIT_MAP: dict[tuple, float | None] = {
    ("NORMAL",   "LOW"):    None,
    ("NORMAL",   "MEDIUM"): None,
    ("NORMAL",   "HIGH"):   None,
    ("ALERT",    "LOW"):    None,
    ("ALERT",    "MEDIUM"): 60.0,
    ("ALERT",    "HIGH"):   60.0,
    ("HIGH",     "LOW"):    30.0,
    ("HIGH",     "MEDIUM"): 30.0,
    ("HIGH",     "HIGH"):   30.0,
    ("CRITICAL", "LOW"):    0.0,
    ("CRITICAL", "MEDIUM"): 0.0,
    ("CRITICAL", "HIGH"):   0.0,
}


@dataclass
class RiskResult:
    risk_score: int
    risk_level: str                    # NORMAL|ALERT|HIGH|CRITICAL
    alcohol_score: int                 # 0–9
    stability_pts: int                 # 0 or 3
    password_pts: int                  # 0 or 3
    vehicle_pts: int                   # 0 or 3
    speed_zone: str                    # LOW|MEDIUM|HIGH
    actions: list        = field(default_factory=list)
    intervention: str    = ""
    speed_limit: object  = None        # float km/h or None
    notify_authority: bool = False

    @property
    def level_fg(self) -> str:
        return LEVEL_COLORS.get(self.risk_level, ("#90CAF9", "#000"))[0]

    @property
    def level_bg(self) -> str:
        return LEVEL_COLORS.get(self.risk_level, ("#90CAF9", "#000"))[1]


class RiskEngine:
    def __init__(self):
        self._last_unstable_time: float = 0.0

    def evaluate(
        self,
        alcohol_score: int,
        stability_passed: bool,
        password_passed,           # bool | None (None = not yet tested)
        vehicle_controlled: bool,
        speed_zone: str,
    ) -> RiskResult:

        stability_pts = 0 if stability_passed else 3
        password_pts  = 0 if (password_passed is None or password_passed) else 3
        vehicle_pts   = 0 if vehicle_controlled else 3
        
        # Track stability for 3-minute monitoring (180s)
        now = time.time()
        is_unstable = (not stability_passed) or (not vehicle_controlled)
        if is_unstable:
            self._last_unstable_time = now

        total = alcohol_score + stability_pts + password_pts + vehicle_pts

        risk_level = "NORMAL"
        for lo, hi, lvl in RISK_LEVELS:
            if lo <= total <= hi:
                risk_level = lvl
                break

        key  = (risk_level, speed_zone)
        
        # Base limit from map
        final_limit = SPEED_LIMIT_MAP.get(key)
        
        # Apply dynamic constraints
        custom_limits = []
        if password_passed is False:
            custom_limits.append(60.0)  # 50% limit for wrong password
            
        if is_unstable or (now - self._last_unstable_time < 180.0):
            custom_limits.append(84.0)  # 70% limit for unstable driving or within 3 min monitor
            
        if final_limit is not None:
            custom_limits.append(final_limit)
            
        if custom_limits:
            final_limit = min(custom_limits)

        return RiskResult(
            risk_score       = total,
            risk_level       = risk_level,
            alcohol_score    = alcohol_score,
            stability_pts    = stability_pts,
            password_pts     = password_pts,
            vehicle_pts      = vehicle_pts,
            speed_zone       = speed_zone,
            actions          = ACTIONS_MAP.get(key, []),
            intervention     = INTERVENTION_MSG.get(key, ""),
            speed_limit      = final_limit,
            notify_authority = risk_level == "CRITICAL",
        )
