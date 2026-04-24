"""Decision logic — combines Behaviour Score, BAC, and Password result."""
from dataclasses import dataclass, field


BAC_LIMIT = 0.03        # above this → engine block
SCORE_LIMIT = 50        # below this → speed limit alert
SCORE_WARNING = 70      # below this → warning zone


@dataclass
class DecisionResult:
    command: str            # ENGINE_OK | SPEED_LIMIT | ENGINE_BLOCK
    reason: str
    score: int
    bac: float
    password_result: str
    reasons: list = field(default_factory=list)

    @property
    def is_blocked(self) -> bool:
        return self.command == "ENGINE_BLOCK"

    @property
    def is_limited(self) -> bool:
        return self.command == "SPEED_LIMIT"

    @property
    def is_ok(self) -> bool:
        return self.command == "ENGINE_OK"


class DecisionEngine:
    def evaluate(
        self,
        behaviour_score: int,
        bac: float,
        password_result: str,
    ) -> DecisionResult:
        reasons: list[str] = []
        command = "ENGINE_OK"

        # --- Password check (highest priority) ---
        if password_result == "FAIL":
            command = "ENGINE_BLOCK"
            reasons.append(f"Password test failed ({self._severity('high')})")

        # --- BAC check ---
        if bac > BAC_LIMIT:
            command = "ENGINE_BLOCK"
            reasons.append(f"BAC {bac:.3f} exceeds limit {BAC_LIMIT}")

        # --- Behaviour score check ---
        if behaviour_score < SCORE_LIMIT:
            if command == "ENGINE_OK":
                command = "SPEED_LIMIT"
            reasons.append(f"Behaviour score {behaviour_score} < {SCORE_LIMIT} (drowsy/unstable)")
        elif behaviour_score < SCORE_WARNING:
            if command == "ENGINE_OK":
                # Warning only, don't override existing commands
                pass
            reasons.append(f"Behaviour score {behaviour_score} in warning zone")

        if not reasons:
            reasons.append("All systems nominal — driver alert and sober")

        return DecisionResult(
            command=command,
            reason="; ".join(reasons),
            score=behaviour_score,
            bac=bac,
            password_result=password_result,
            reasons=reasons,
        )

    @staticmethod
    def _severity(level: str) -> str:
        return {"high": "⚠ HIGH", "med": "⚠ MED", "low": "ℹ LOW"}.get(level, level)
