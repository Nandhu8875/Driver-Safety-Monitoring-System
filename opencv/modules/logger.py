"""Session logger — full integrated schema."""
import csv
import os
from datetime import datetime

LOG_DIR  = "logs"
LOG_FILE = os.path.join(LOG_DIR, "session_log.csv")

HEADERS = [
    "timestamp",
    "behaviour_score", "behaviour_flag",
    "alcohol_score", "alcohol_label",
    "bac", "bac_status",
    "risk_score", "risk_level",
    "stability_passed", "password_result",
    "speed_kmh", "speed_zone", "vehicle_control",
    "intervention", "actions",
]


class SessionLogger:
    def __init__(self, path: str = LOG_FILE):
        self.path = path
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if not os.path.exists(path):
            with open(path, "w", newline="", encoding="utf-8") as f:
                csv.DictWriter(f, fieldnames=HEADERS).writeheader()

    def log(self, **kwargs) -> dict:
        row = {h: kwargs.get(h, "") for h in HEADERS}
        row["timestamp"] = datetime.now().isoformat(timespec="seconds")
        with open(self.path, "a", newline="", encoding="utf-8") as f:
            csv.DictWriter(f, fieldnames=HEADERS).writerow(row)
        return row

    def read_last(self, n: int = 10) -> list[dict]:
        if not os.path.exists(self.path):
            return []
        with open(self.path, "r", encoding="utf-8") as f:
            return list(csv.DictReader(f))[-n:]
