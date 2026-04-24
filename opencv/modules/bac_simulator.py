"""BAC (Blood Alcohol Content) Simulator — random or manual override."""
import random


class BACSimulator:
    BAC_MIN = 0.0
    BAC_MAX = 0.15  # Extended range for manual testing

    def __init__(self):
        self._bac: float | None = None
        self._manual: bool = False

    # ------------------------------------------------------------------ #
    def randomize(self) -> float:
        """Generate a random BAC between 0.0 and 0.08."""
        self._bac = round(random.uniform(0.0, 0.08), 3)
        self._manual = False
        return self._bac

    def set_bac(self, value: float):
        """Manually set BAC (0.0 – 0.15) for testing."""
        self._bac = round(max(self.BAC_MIN, min(self.BAC_MAX, float(value))), 3)
        self._manual = True

    def get_bac(self) -> float:
        if self._bac is None:
            self.randomize()
        return self._bac

    def is_manual(self) -> bool:
        return self._manual

    def get_status_label(self) -> str:
        bac = self.get_bac()
        if bac == 0.0:
            return "SOBER"
        elif bac <= 0.02:
            return "MINIMAL"
        elif bac <= 0.03:
            return "BORDERLINE"
        elif bac <= 0.05:
            return "IMPAIRED"
        else:
            return "DRUNK"
