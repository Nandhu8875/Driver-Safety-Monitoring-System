"""Hardware simulation — maps commands to console output and GUI colours."""
from datetime import datetime


COMMAND_INFO = {
    "ENGINE_OK": {
        "message": "Engine OK: Normal Mode",
        "icon": "✅",
        "color": "#00E676",          # bright green
        "bg_color": "#003300",
        "console": "\033[92m",       # bright green ANSI
    },
    "SPEED_LIMIT": {
        "message": "Alert: Speed Limit Applied",
        "icon": "⚠️",
        "color": "#FFD600",          # amber
        "bg_color": "#332800",
        "console": "\033[93m",       # yellow ANSI
    },
    "ENGINE_BLOCK": {
        "message": "Alert: Engine Blocked",
        "icon": "🚫",
        "color": "#FF1744",          # vivid red
        "bg_color": "#330000",
        "console": "\033[91m",       # red ANSI
    },
    "NO_FACE": {
        "message": "Warning: No Face Detected",
        "icon": "👁️",
        "color": "#FF6D00",          # deep orange
        "bg_color": "#2a1700",
        "console": "\033[91m",
    },
    "PENDING": {
        "message": "Awaiting Session Start…",
        "icon": "⏳",
        "color": "#90CAF9",          # light blue
        "bg_color": "#0a1929",
        "console": "\033[94m",
    },
}

_RESET = "\033[0m"


class HardwareSimulator:
    def execute(self, command: str, reason: str = "") -> dict:
        info = COMMAND_INFO.get(command, COMMAND_INFO["ENGINE_OK"])
        ts = datetime.now().strftime("%H:%M:%S")
        icon = info["icon"]
        msg = info["message"]
        col = info["console"]

        print(f"{col}[{ts}] {icon}  {msg}{_RESET}")
        if reason:
            print(f"       └─ {reason}")

        return info

    @staticmethod
    def get_info(command: str) -> dict:
        return COMMAND_INFO.get(command, COMMAND_INFO["ENGINE_OK"])
