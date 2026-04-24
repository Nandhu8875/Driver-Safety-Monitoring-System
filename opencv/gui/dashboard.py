"""
Integrated Safety Monitoring Dashboard — Tkinter GUI
======================================================
Layout:
  Header     — App title | Session timer | Remaining time
  Left       — Live camera feed
  Centre     — Risk score gauge | Alcohol breakdown | BAC bar
  Right      — Vehicle panel | Tests panel | Controls
  Banner     — Intervention message
  Footer     — Scrolling session log
"""
import tkinter as tk
from tkinter import font as _tkfont
import time
import math
from PIL import Image, ImageTk
import cv2

# ── Colour palette ────────────────────────────────────────────────────
BG        = "#0D1117"
BG_CARD   = "#161B22"
BG_CARD2  = "#1C2128"
BORDER    = "#30363D"
ACCENT    = "#58A6FF"
TEXT_PRI  = "#E6EDF3"
TEXT_SEC  = "#8B949E"
GREEN     = "#3FB950"
YELLOW    = "#D29922"
RED       = "#F85149"
ORANGE    = "#DB6D28"
CRITICAL  = "#FF1744"

RISK_COL = {
    "NORMAL"  : ("#3FB950", "#0D2818"),
    "ALERT"   : ("#D29922", "#2A1F00"),
    "HIGH"    : ("#F85149", "#2D0F0D"),
    "CRITICAL": ("#FF1744", "#1A0000"),
}
RISK_ICON = {
    "NORMAL"  : "✅",
    "ALERT"   : "⚠️",
    "HIGH"    : "🔴",
    "CRITICAL": "🚫",
}


# ════════════════════════════════════════════════════════════════════════
#  Reusable widgets
# ════════════════════════════════════════════════════════════════════════

def _card(parent, title: str, **kw) -> tk.Frame:
    outer = tk.Frame(parent, bg=BG_CARD,
                     highlightbackground=BORDER, highlightthickness=1, **kw)
    tk.Label(outer, text=title, bg=BG_CARD, fg=ACCENT,
             font=("Segoe UI", 9, "bold"), anchor="w",
             padx=8, pady=3).pack(fill="x")
    tk.Frame(outer, bg=BORDER, height=1).pack(fill="x")
    return outer


class RiskGauge(tk.Canvas):
    """Arc gauge 0–15 with four colour zones."""

    ZONES = [
        (0,  3,  "#3FB950"),  # NORMAL  green
        (4,  6,  "#D29922"),  # ALERT   amber
        (7,  9,  "#F85149"),  # HIGH    red
        (10, 15, "#FF1744"),  # CRIT    vivid red
    ]
    MAX = 15

    def __init__(self, parent, size=210, **kw):
        super().__init__(parent, width=size, height=size,
                         bg=BG_CARD, highlightthickness=0, **kw)
        self._s   = size
        self._val = 0
        self._tgt = 0
        self._draw(0, "NORMAL")

    def set_value(self, val: int, level: str):
        self._tgt   = max(0, min(self.MAX, val))
        self._level = level
        self._animate()

    def _animate(self):
        if abs(self._val - self._tgt) > 0.3:
            self._val += (self._tgt - self._val) * 0.18
            self._draw(self._val, getattr(self, "_level", "NORMAL"))
            self.after(28, self._animate)
        else:
            self._val = self._tgt
            self._draw(self._val, getattr(self, "_level", "NORMAL"))

    def _draw(self, val: float, level: str):
        self.delete("all")
        s   = self._s
        pad = 16
        x0, y0, x1, y1 = pad, pad, s - pad, s - pad
        cx, cy = s // 2, s // 2

        # Background track
        self.create_arc(x0, y0, x1, y1, start=225, extent=-270,
                        style="arc", outline=BG_CARD2, width=15)

        # Zone arcs (dim solid background colour bands)
        DIM = {"#3FB950": "#1a4d22", "#D29922": "#4d3800",
               "#F85149": "#4d1009", "#FF1744": "#4a0000"}
        for lo, hi, col in self.ZONES:
            s_ang = 225 - (lo / self.MAX) * 270
            e_ext = -((hi - lo + 1) / self.MAX) * 270
            self.create_arc(x0 + 4, y0 + 4, x1 - 4, y1 - 4,
                            start=s_ang, extent=e_ext,
                            style="arc", outline=DIM.get(col, "#333"), width=6)

        # Filled arc
        pct = val / self.MAX
        col = RISK_COL.get(level, RISK_COL["NORMAL"])[0]
        if pct > 0:
            self.create_arc(x0, y0, x1, y1,
                            start=225, extent=-(pct * 270),
                            style="arc", outline=col, width=15)

        # Score
        self.create_text(cx, cy - 10, text=f"{int(val)}",
                         fill=TEXT_PRI, font=("Segoe UI", 30, "bold"))
        self.create_text(cx, cy + 14, text=f"/ {self.MAX}  RISK",
                         fill=TEXT_SEC, font=("Segoe UI", 8, "bold"))
        self.create_text(cx, cy + 30, text=level,
                         fill=col, font=("Segoe UI", 10, "bold"))


class AlcoholBar(tk.Canvas):
    """Compact horizontal alcohol score bar 0–9."""

    def __init__(self, parent, **kw):
        super().__init__(parent, height=28, bg=BG_CARD,
                         highlightthickness=0, **kw)
        self._val = 0
        self.bind("<Configure>", lambda _: self._draw(self._val))

    def set_value(self, v: int):
        self._val = max(0, min(9, v))
        self._draw(self._val)

    def _draw(self, v: int):
        self.delete("all")
        w = self.winfo_width() or 300
        pad = 8
        bw  = w - 2 * pad
        self.create_rectangle(pad, 6, pad + bw, 22,
                               fill=BG_CARD2, outline=BORDER)
        if v > 0:
            pct = v / 9
            col = GREEN if v <= 3 else (YELLOW if v <= 6 else RED)
            self.create_rectangle(pad + 1, 7, pad + int(pct * bw), 21,
                                   fill=col, outline="")
        # Threshold markers
        for thresh, col in [(4, YELLOW), (7, RED)]:
            x = pad + int((thresh / 9) * bw)
            self.create_line(x, 3, x, 25, fill=col, width=1, dash=(3, 2))
        self.create_text(w // 2, 14, text=f"Alcohol Score: {v} / 9",
                         fill=TEXT_PRI, font=("Segoe UI", 8, "bold"))


class BACBar(tk.Canvas):
    def __init__(self, parent, **kw):
        super().__init__(parent, height=32, bg=BG_CARD,
                         highlightthickness=0, **kw)
        self._bac = 0.0
        self.bind("<Configure>", lambda _: self._draw(self._bac))

    def set_bac(self, bac: float):
        self._bac = bac
        self._draw(bac)

    def _draw(self, bac: float):
        self.delete("all")
        w   = self.winfo_width() or 300
        pad = 8
        bw  = w - 2 * pad
        self.create_rectangle(pad, 8, pad + bw, 22, fill=BG_CARD2, outline=BORDER)
        pct = bac / 0.15
        if pct > 0:
            col = GREEN if bac <= 0.02 else (YELLOW if bac <= 0.03 else RED)
            self.create_rectangle(pad + 1, 9, pad + int(pct * bw), 21,
                                   fill=col, outline="")
        lx = pad + int((0.03 / 0.15) * bw)
        self.create_line(lx, 4, lx, 26, fill=RED, width=2, dash=(4, 2))
        col2 = GREEN if bac <= 0.02 else (YELLOW if bac <= 0.03 else RED)
        self.create_text(w // 2, 5, text=f"BAC: {bac:.3f}",
                         fill=col2, font=("Segoe UI", 8, "bold"), anchor="n")


class SpeedGauge(tk.Canvas):
    """Semi-circular speedometer."""

    def __init__(self, parent, size=160, **kw):
        super().__init__(parent, width=size, height=size // 2 + 30,
                         bg=BG_CARD, highlightthickness=0, **kw)
        self._s   = size
        self._spd = 0.0
        self._draw(0)

    def set_speed(self, kmh: float):
        self._spd = kmh
        self._draw(kmh)

    def _draw(self, spd: float):
        self.delete("all")
        s   = self._s
        r   = (s - 20) // 2
        cx  = s // 2
        cy  = r + 10

        # Background semi-arc (180°)
        self.create_arc(cx - r, cy - r, cx + r, cy + r,
                        start=0, extent=180, style="arc",
                        outline=BG_CARD2, width=12)

        # Zone arcs
        DIM = {"#3FB950": "#1a4d22", "#D29922": "#4d3800", "#F85149": "#4d1009"}
        zones = [(0, 60, "#3FB950"), (60, 120, "#D29922"), (120, 180, "#F85149")]
        for lo, hi, col in zones:
            self.create_arc(cx - r, cy - r, cx + r, cy + r,
                            start=lo, extent=hi - lo, style="arc",
                            outline=DIM.get(col, "#333"), width=8)

        # Needle
        MAX_SPD = 120
        ang = 180 - (min(spd, MAX_SPD) / MAX_SPD) * 180
        rad = math.radians(ang)
        nx  = cx + int((r - 14) * math.cos(rad))
        ny  = cy - int((r - 14) * math.sin(rad))
        col = GREEN if spd <= 30 else (YELLOW if spd <= 60 else RED)
        self.create_line(cx, cy, nx, ny, fill=col, width=3)
        self.create_oval(cx - 5, cy - 5, cx + 5, cy + 5, fill=BG_CARD2, outline=col)

        # Speed text
        self.create_text(cx, cy + 14, text=f"{spd:.0f}",
                         fill=TEXT_PRI, font=("Segoe UI", 18, "bold"))
        self.create_text(cx, cy + 30, text="km/h",
                         fill=TEXT_SEC, font=("Segoe UI", 8))


# ════════════════════════════════════════════════════════════════════════
#  Password dialog (6-8 chars, countdown timer)
# ════════════════════════════════════════════════════════════════════════

class PasswordDialog(tk.Toplevel):
    def __init__(self, parent, password: str, pt_module, on_done):
        super().__init__(parent)
        self.title("⚡ Alertness Challenge")
        self.configure(bg=BG)
        self.resizable(False, False)
        self.grab_set()
        self._pt       = pt_module
        self._on_done  = on_done
        self._password = password
        self._done     = False

        pw, ph = 500, 370
        px = parent.winfo_x() + (parent.winfo_width()  - pw) // 2
        py = parent.winfo_y() + (parent.winfo_height() - ph) // 2
        self.geometry(f"{pw}x{ph}+{px}+{py}")

        self._build()
        self._tick_timer()

    def _build(self):
        f = tk.Frame(self, bg=BG, padx=30, pady=22)
        f.pack(fill="both", expand=True)

        tk.Label(f, text="🔑  ALERTNESS CHALLENGE",
                 bg=BG, fg=ACCENT, font=("Segoe UI", 14, "bold")).pack(pady=(0,6))
        tk.Label(f, text="Type the code exactly as shown within 17 seconds.",
                 bg=BG, fg=TEXT_SEC, font=("Segoe UI", 9)).pack(pady=(0,12))

        # Password display
        pw_frame = tk.Frame(f, bg=BG_CARD, pady=14, padx=24,
                            highlightbackground=ACCENT, highlightthickness=2)
        pw_frame.pack(fill="x", pady=(0, 12))
        tk.Label(pw_frame, text=self._password, bg=BG_CARD, fg="#FFD700",
                 font=("Consolas", 30, "bold")).pack()

        # Countdown bar canvas
        self._timer_canvas = tk.Canvas(f, height=10, bg=BG_CARD2,
                                        highlightthickness=0)
        self._timer_canvas.pack(fill="x", pady=(0, 10))
        self._timer_lbl = tk.StringVar(value="17.0 s")
        tk.Label(f, textvariable=self._timer_lbl, bg=BG, fg=YELLOW,
                 font=("Segoe UI", 9)).pack()

        # Entry
        self._var = tk.StringVar()
        e = tk.Entry(f, textvariable=self._var, font=("Consolas", 20),
                     bg=BG_CARD2, fg=TEXT_PRI, insertbackground=TEXT_PRI,
                     relief="flat", justify="center",
                     highlightbackground=BORDER, highlightthickness=1)
        e.pack(fill="x", ipady=8, pady=(8, 8))
        e.focus_set()
        e.bind("<Return>", lambda _: self._submit())

        self._msg = tk.StringVar(value=f"{self._pt.max_attempts} attempts remaining")
        tk.Label(f, textvariable=self._msg, bg=BG, fg=TEXT_SEC,
                 font=("Segoe UI", 9)).pack(pady=(0, 10))

        tk.Button(f, text="SUBMIT", command=self._submit,
                  bg=ACCENT, fg=BG, font=("Segoe UI", 11, "bold"),
                  relief="flat", cursor="hand2", padx=30, pady=7,
                  activebackground="#79BFFF").pack()

    def _tick_timer(self):
        if self._done or not self.winfo_exists():
            return
        rem = self._pt.seconds_remaining()
        self._timer_lbl.set(f"{rem:.1f} s")
        # Redraw bar
        w = self._timer_canvas.winfo_width() or 440
        self._timer_canvas.delete("all")
        pct = rem / self._pt.timeout_sec
        col = GREEN if pct > 0.5 else (YELLOW if pct > 0.25 else RED)
        self._timer_canvas.create_rectangle(0, 0, int(pct * w), 10,
                                             fill=col, outline="")
        if rem <= 0:
            self._timeout()
            return
        self.after(100, self._tick_timer)

    def _timeout(self):
        self._done = True
        self._pt.validate("__TIMEOUT__")
        self._on_done("FAIL")
        if self.winfo_exists():
            self.destroy()

    def _submit(self):
        if self._done:
            return
        result = self._pt.validate(self._var.get())
        if result == "PASS":
            self._done = True
            self._on_done("PASS")
            self.destroy()
        elif result == "FAIL":
            self._done = True
            self._msg.set("❌ FAILED")
            self.after(900, lambda: (self._on_done("FAIL"),
                                     self.destroy() if self.winfo_exists() else None))
        else:
            self._msg.set(f"❌ Wrong! {self._pt.remaining_attempts()} attempt(s) left")
            self._var.set("")


# ════════════════════════════════════════════════════════════════════════
#  Main Dashboard
# ════════════════════════════════════════════════════════════════════════

class Dashboard(tk.Tk):
    REFRESH = 33   # ms (~30 fps)

    def __init__(self, state: dict):
        super().__init__()
        self._st    = state
        self._photo = None

        self.title("🚗  Integrated Safety Monitoring System")
        self.configure(bg=BG)
        self.minsize(1100, 680)
        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        self.geometry(f"1280x700+{(sw-1280)//2}+{(sh-700)//2}")

        self._build()
        self.after(self.REFRESH, self._refresh)

    # ================================================================== #
    #  Build UI
    # ================================================================== #
    def _build(self):
        # ── Header ──────────────────────────────────────────────────────
        hdr = tk.Frame(self, bg="#010409", pady=8)
        hdr.pack(fill="x")

        tk.Label(hdr, text="🚗  INTEGRATED SAFETY MONITORING SYSTEM",
                 bg="#010409", fg=TEXT_PRI,
                 font=("Segoe UI", 14, "bold")).pack(side="left", padx=16)

        right_hdr = tk.Frame(hdr, bg="#010409")
        right_hdr.pack(side="right", padx=14)
        
        # Add big start/stop buttons to header!
        self._start_btn = tk.Button(right_hdr, text="▶ START SESSION",
                                     command=self._on_start,
                                     bg=GREEN, fg="#000",
                                     font=("Segoe UI", 10, "bold"),
                                     relief="flat", cursor="hand2",
                                     padx=12, pady=4)
        self._start_btn.pack(side="left", padx=10)
        tk.Button(right_hdr, text="⏹ STOP",
                  command=self._on_stop,
                  bg=RED, fg="#FFF", font=("Segoe UI", 10, "bold"),
                  relief="flat", cursor="hand2", padx=12, pady=4).pack(side="left", padx=(0, 20))

        self._sess_var = tk.StringVar(value="Session: --:--:--")
        self._rem_var  = tk.StringVar(value="Remaining: 01:00:00")
        tk.Label(right_hdr, textvariable=self._sess_var,
                 bg="#010409", fg=GREEN,
                 font=("Segoe UI", 10, "bold")).pack(side="left", padx=10)
        tk.Label(right_hdr, textvariable=self._rem_var,
                 bg="#010409", fg=TEXT_SEC,
                 font=("Segoe UI", 10)).pack(side="left")

        # ── Body ─────────────────────────────────────────────────────────
        body = tk.Frame(self, bg=BG)
        body.pack(fill="both", expand=True, padx=8, pady=6)

        # Left — camera
        left = tk.Frame(body, bg=BG)
        left.pack(side="left", fill="both", expand=True, padx=(0, 6))

        cam_card = _card(left, "📷  LIVE CAMERA FEED")
        cam_card.pack(fill="both", expand=True, pady=(0, 6))
        self._cam_lbl = tk.Label(cam_card, bg="#000")
        self._cam_lbl.pack(fill="both", expand=True, padx=2, pady=2)

        # Behaviour row
        beh_card = _card(left, "🧠  BEHAVIOUR METRICS")
        beh_card.pack(fill="x")
        beh_inner = tk.Frame(beh_card, bg=BG_CARD)
        beh_inner.pack(fill="x", padx=8, pady=4)
        self._beh_vars = {}
        for label in ("Score", "EAR", "Tilt", "Blinks", "PERCLOS", "Flag"):
            v = tk.StringVar(value=f"{label}: —")
            self._beh_vars[label] = v
            tk.Label(beh_inner, textvariable=v, bg=BG_CARD, fg=TEXT_PRI,
                     font=("Consolas", 10), anchor="w").pack(
                         side="left", padx=10, pady=2)

        # ── Centre — risk + alcohol ──────────────────────────────────────
        centre = tk.Frame(body, bg=BG, width=310)
        centre.pack(side="left", fill="y", padx=(0, 6))
        centre.pack_propagate(False)

        # Risk gauge
        risk_card = _card(centre, "⚡  RISK SCORE")
        risk_card.pack(fill="x", pady=(0, 6))
        self._risk_gauge = RiskGauge(risk_card, size=200)
        self._risk_gauge.pack(pady=4)
        self._interv_var = tk.StringVar(value="Awaiting session start…")
        self._interv_lbl = tk.Label(risk_card, textvariable=self._interv_var,
                                     bg=BG_CARD, fg=TEXT_SEC,
                                     font=("Segoe UI", 8), wraplength=280,
                                     justify="center")
        self._interv_lbl.pack(pady=(0, 6))

        # Alcohol breakdown
        alc_card = _card(centre, "🍺  ALCOHOL SCORE BREAKDOWN")
        alc_card.pack(fill="x", pady=(0, 6))
        self._alc_bar = AlcoholBar(alc_card)
        self._alc_bar.pack(fill="x", padx=8, pady=4)

        factors = [
            ("speech_proxy",     "1. Slurred Speech",   2),
            ("unsteady_posture", "2. Unsteady Posture",  2),
            ("delayed_reaction", "3. Delayed Reaction",  2),
            ("red_eyes",         "4. Red Eyes",          1),
            ("mood_signs",       "5. Mood / Aggression", 1),
            ("limb_movement",    "6. Limb Movement",     1),
        ]
        self._alc_factor_vars: dict = {}
        for key, label, max_pts in factors:
            row = tk.Frame(alc_card, bg=BG_CARD)
            row.pack(fill="x", padx=8, pady=1)
            tk.Label(row, text=label, bg=BG_CARD, fg=TEXT_SEC,
                     font=("Segoe UI", 8), anchor="w", width=20).pack(side="left")
            v = tk.StringVar(value=f"0 / {max_pts}")
            lbl = tk.Label(row, textvariable=v, bg=BG_CARD, fg=GREEN,
                           font=("Consolas", 9, "bold"), width=6)
            lbl.pack(side="right")
            self._alc_factor_vars[key] = (v, lbl, max_pts)

        # BAC
        bac_card = _card(centre, "🧪  BAC LEVEL")
        bac_card.pack(fill="x", pady=(0, 6))
        self._bac_bar = BACBar(bac_card)
        self._bac_bar.pack(fill="x", padx=8, pady=4)
        self._bac_lbl_var = tk.StringVar(value="0.000 — SOBER")
        tk.Label(bac_card, textvariable=self._bac_lbl_var,
                 bg=BG_CARD, fg=TEXT_SEC, font=("Segoe UI", 8)).pack(pady=(0, 4))
        # Slider
        sl_row = tk.Frame(bac_card, bg=BG_CARD)
        sl_row.pack(fill="x", padx=8, pady=(0, 6))
        tk.Label(sl_row, text="Manual override:", bg=BG_CARD, fg=TEXT_SEC,
                 font=("Segoe UI", 8)).pack(anchor="w")
        self._bac_slider = tk.DoubleVar(value=0.0)
        tk.Scale(sl_row, variable=self._bac_slider,
                 from_=0.0, to=0.15, resolution=0.001, orient="horizontal",
                 bg=BG_CARD, fg=TEXT_PRI, troughcolor=BG_CARD2,
                 highlightthickness=0, sliderlength=14,
                 command=self._on_bac_slide).pack(fill="x")

        # ── Right — vehicle + tests + controls ──────────────────────────
        right = tk.Frame(body, bg=BG, width=290)
        right.pack(side="right", fill="y")
        right.pack_propagate(False)

        # Vehicle panel
        veh_card = _card(right, "🚗  VEHICLE MONITOR")
        veh_card.pack(fill="x", pady=(0, 6))
        self._spd_gauge = SpeedGauge(veh_card, size=150)
        self._spd_gauge.pack(pady=4)

        # ★ Bridge status badge
        self._bridge_badge = tk.Label(veh_card, text="📡  DEMO MODE  (no STM32)",
                                       bg=BG_CARD, fg=ORANGE,
                                       font=("Segoe UI", 8, "bold"))
        self._bridge_badge.pack(pady=(0, 2))

        spd_row = tk.Frame(veh_card, bg=BG_CARD)
        spd_row.pack(fill="x", padx=8, pady=(0, 4))
        tk.Label(spd_row, text="Set speed (km/h):", bg=BG_CARD, fg=TEXT_SEC,
                 font=("Segoe UI", 8)).pack(anchor="w")
        self._spd_slider = tk.DoubleVar(value=80.0)   # default 80 km/h demo
        tk.Scale(spd_row, variable=self._spd_slider,
                 from_=0, to=120, resolution=1, orient="horizontal",
                 bg=BG_CARD, fg=TEXT_PRI, troughcolor=BG_CARD2,
                 highlightthickness=0, sliderlength=14,
                 command=self._on_spd_slide).pack(fill="x")

        veh_info = tk.Frame(veh_card, bg=BG_CARD)
        veh_info.pack(fill="x", padx=8, pady=(0, 6))
        self._zone_var = tk.StringVar(value="Zone: —")
        self._limit_var = tk.StringVar(value="Limit: —")
        self._ctrl_var = tk.StringVar(value="Control: —")
        self._accel_var = tk.StringVar(value="Accel: —")
        for v in (self._zone_var, self._limit_var, self._ctrl_var, self._accel_var):
            tk.Label(veh_info, textvariable=v, bg=BG_CARD, fg=TEXT_PRI,
                     font=("Consolas", 9), anchor="w").pack(fill="x")

        # Bad driving toggle
        self._bad_var = tk.BooleanVar(value=False)
        tk.Checkbutton(veh_card, text="⚡ Simulate bad driving",
                       variable=self._bad_var, command=self._on_bad_toggle,
                       bg=BG_CARD, fg=ORANGE, selectcolor=BG_CARD2,
                       font=("Segoe UI", 9), activebackground=BG_CARD).pack(
                           anchor="w", padx=8, pady=(0, 6))

        # Tests panel
        test_card = _card(right, "🔑  ALERTNESS TESTS")
        test_card.pack(fill="x", pady=(0, 6))

        self._stab_var   = tk.StringVar(value="Stability: NOT TESTED")
        self._pass_var   = tk.StringVar(value="Password:  NOT TESTED")
        self._next_s_var = tk.StringVar(value="Next stability: –")
        self._next_p_var = tk.StringVar(value="Next password:  –")
        for v in (self._stab_var, self._pass_var,
                  self._next_s_var, self._next_p_var):
            tk.Label(test_card, textvariable=v, bg=BG_CARD, fg=TEXT_PRI,
                     font=("Consolas", 9), anchor="w", padx=8).pack(
                         fill="x", pady=1)

        btn_row = tk.Frame(test_card, bg=BG_CARD)
        btn_row.pack(fill="x", padx=8, pady=6)
        tk.Button(btn_row, text="🔒 Password Test",
                  command=self._trigger_password,
                  bg=ACCENT, fg=BG, font=("Segoe UI", 9, "bold"),
                  relief="flat", cursor="hand2", pady=5,
                  activebackground="#79BFFF").pack(side="left", fill="x",
                                                    expand=True, padx=(0, 3))
        tk.Button(btn_row, text="🏃 Stability Test",
                  command=self._trigger_stability,
                  bg=BG_CARD2, fg=TEXT_PRI, font=("Segoe UI", 9, "bold"),
                  relief="flat", cursor="hand2", pady=5).pack(side="left",
                                                               fill="x",
                                                               expand=True)

        # Risk score breakdown
        score_card = _card(right, "📊  SCORE BREAKDOWN")
        score_card.pack(fill="x", pady=(0, 6))
        self._score_items: dict[str, tk.StringVar] = {}
        for label in ("Alcohol (0-9)", "Stability (+3)",
                      "Password (+3)", "Vehicle (+3)", "TOTAL RISK"):
            row = tk.Frame(score_card, bg=BG_CARD)
            row.pack(fill="x", padx=8, pady=1)
            tk.Label(row, text=label, bg=BG_CARD, fg=TEXT_SEC,
                     font=("Segoe UI", 8), anchor="w", width=18).pack(side="left")
            v = tk.StringVar(value="—")
            tk.Label(row, textvariable=v, bg=BG_CARD, fg=TEXT_PRI,
                     font=("Consolas", 9, "bold"), anchor="e").pack(side="right")
            self._score_items[label] = v

        # (Controls moved to header)

        # ── Intervention banner ────────────────────────────────────────
        self._banner = tk.Label(self, text="⏳  Awaiting session start…",
                                 bg=RISK_COL["NORMAL"][1],
                                 fg=RISK_COL["NORMAL"][0],
                                 font=("Segoe UI", 11, "bold"),
                                 pady=8)
        self._banner.pack(fill="x", padx=8, pady=(0, 4))

        # ── Log panel ─────────────────────────────────────────────────
        log_card = _card(self, "📋  SESSION LOG")
        log_card.pack(fill="x", padx=8, pady=(0, 6))
        self._log_text = tk.Text(log_card, height=4, bg=BG_CARD2, fg=TEXT_SEC,
                                  font=("Consolas", 8), relief="flat",
                                  wrap="word", state="disabled")
        self._log_text.pack(fill="x", padx=4, pady=4)

    # ================================================================== #
    #  Handlers
    # ================================================================== #
    def _on_bac_slide(self, val):
        self._st["bac_override"] = float(val)
        self._st["bac_manual"]   = True

    def _on_spd_slide(self, val):
        self._st["speed_override"] = float(val)

    def _on_bad_toggle(self):
        self._st["bad_driving"] = self._bad_var.get()

    def _on_start(self):
        self._st["running"] = True
        self._start_btn.configure(state="disabled")
        self._trigger_password()   # pre-start password required

    def _on_stop(self):
        self._st["running"] = False
        self._start_btn.configure(state="normal")
        self._banner.configure(text="⏹  Session stopped",
                                bg=BG_CARD, fg=TEXT_SEC)

    def _trigger_password(self):
        pt  = self._st.get("password_test")
        sm  = self._st.get("session_mgr")
        if pt is None:
            return
        pt.generate()
        self._pass_var.set("Password:  ⏳ IN PROGRESS")

        def on_done(result: str):
            self._st["password_result"] = result
            col  = GREEN if result == "PASS" else RED
            icon = "✅" if result == "PASS" else "❌"
            self._pass_var.set(f"Password:  {icon} {result}")
            if sm:
                sm.record_password(result == "PASS")

        PasswordDialog(self, pt.password, pt, on_done)

    def _trigger_stability(self):
        """Assess stability from recent behaviour score."""
        br  = self._st.get("behaviour_result")
        sm  = self._st.get("session_mgr")
        if br is None:
            return
        # Simple: score >= 60 → PASS
        passed = br.score >= 60
        self._st["stability_passed"] = passed
        icon = "✅ PASS" if passed else "❌ FAIL"
        self._stab_var.set(f"Stability: {icon}")
        if sm:
            sm.record_stability(passed)

    # ================================================================== #
    #  Refresh loop
    # ================================================================== #
    def _refresh(self):
        self._pull_frame()
        self._pull_behaviour()
        self._pull_alcohol()
        self._pull_bac()
        self._pull_vehicle()
        self._pull_risk()
        self._pull_session()
        self._pull_log()
        self._check_triggers()
        self._update_clock()
        self.after(self.REFRESH, self._refresh)

    def _update_clock(self):
        pass  # clock now in session display

    def _pull_frame(self):
        f = self._st.get("frame")
        if f is None:
            return
        h, w = f.shape[:2]
        scale = min(640 / w, 360 / h)
        nw, nh = int(w * scale), int(h * scale)
        rgb   = cv2.cvtColor(cv2.resize(f, (nw, nh)), cv2.COLOR_BGR2RGB)
        self._photo = ImageTk.PhotoImage(Image.fromarray(rgb))
        self._cam_lbl.configure(image=self._photo)

    def _pull_behaviour(self):
        br = self._st.get("behaviour_result")
        if not br:
            return
        col = GREEN if br.flag == "NORMAL" else (YELLOW if br.flag == "WARNING" else RED)
        vals = {
            "Score"  : f"Score: {br.score}",
            "EAR"    : f"EAR: {br.ear:.3f}",
            "Tilt"   : f"Tilt: {br.tilt_angle:+.1f}°",
            "Blinks" : f"Blinks: {br.blink_rate:.1f}/m",
            "PERCLOS": f"PERCLOS: {br.perclos*100:.1f}%",
            "Flag"   : f"▶ {br.flag}",
        }
        for k, v in vals.items():
            self._beh_vars[k].set(v)

    def _pull_alcohol(self):
        bd = self._st.get("alcohol_breakdown")
        if bd is None:
            return
        self._alc_bar.set_value(bd.total)
        factor_data = bd.as_dict()
        for key, (var, lbl, max_pts) in self._alc_factor_vars.items():
            val = factor_data.get(key, (0, max_pts))[0]
            var.set(f"{val} / {max_pts}")
            lbl.configure(fg=(RED if val == max_pts and val > 0
                               else (YELLOW if val > 0 else GREEN)))

    def _pull_bac(self):
        bac    = self._st.get("bac", 0.0)
        status = self._st.get("bac_status", "—")
        self._bac_bar.set_bac(bac)
        col = GREEN if bac <= 0.02 else (YELLOW if bac <= 0.03 else RED)
        self._bac_lbl_var.set(f"{bac:.3f}  —  {status}")

    def _pull_vehicle(self):
        vs = self._st.get("vehicle_state")
        if vs is None:
            return
        self._spd_gauge.set_speed(vs.speed)
        zcol = {"LOW": GREEN, "MEDIUM": YELLOW, "HIGH": RED}.get(vs.speed_zone, TEXT_PRI)
        self._zone_var.set(f"Zone:    {vs.speed_zone}")
        ccol = GREEN if vs.is_controlled else RED
        self._ctrl_var.set(f"Control: {vs.control_label}")
        self._accel_var.set(f"Accel:   {vs.acceleration:+.1f} km/h")

        # ★ Bridge status badge
        if self._st.get("bridge_connected", False):
            port_name = self._st.get("bridge_port", "STM32")
            self._bridge_badge.configure(
                text=f"🔌  STM32 LIVE  ({port_name})",
                fg=GREEN
            )
        else:
            self._bridge_badge.configure(
                text="📡  DEMO MODE  (no STM32)",
                fg=ORANGE
            )
        # Sync slider to actual speed when bridge connected
        if self._st.get("bridge_connected", False):
            self._spd_slider.set(vs.speed)

    def _pull_risk(self):
        rr = self._st.get("risk_result")
        if rr is None:
            return
            
        if rr.speed_limit is None:
            self._limit_var.set("Limit:   NORMAL")
        else:
            self._limit_var.set(f"Limit:   {rr.speed_limit:.0f} km/h (RESTRICTED)")

        self._risk_gauge.set_value(rr.risk_score, rr.risk_level)
        fg, bg = RISK_COL.get(rr.risk_level, ("#90CAF9", "#0a1929"))
        icon   = RISK_ICON.get(rr.risk_level, "")
        self._banner.configure(
            text=f"{icon}  {rr.intervention}",
            fg=fg, bg=bg,
        )
        self._interv_var.set(rr.intervention)
        self._interv_lbl.configure(fg=fg)

        # Score breakdown
        items = {
            "Alcohol (0-9)": str(rr.alcohol_score),
            "Stability (+3)": f"+{rr.stability_pts}",
            "Password (+3)" : f"+{rr.password_pts}",
            "Vehicle (+3)"  : f"+{rr.vehicle_pts}",
            "TOTAL RISK"    : f"{rr.risk_score} ({rr.risk_level})",
        }
        for label, val in items.items():
            if label in self._score_items:
                self._score_items[label].set(val)

    def _pull_session(self):
        sm = self._st.get("session_mgr")
        if sm is None or not sm.is_active():
            return
        self._sess_var.set(f"Session: {sm.elapsed_str()}")
        self._rem_var.set(f"Remaining: {sm.remaining_str()}")
        # Next test countdowns
        ns = int(sm.next_stability_in())
        np_ = int(sm.next_password_in())
        self._next_s_var.set(f"Next stability: {ns//60:02d}:{ns%60:02d}")
        self._next_p_var.set(f"Next password:  {np_//60:02d}:{np_%60:02d}")

    def _pull_log(self):
        rows = self._st.get("log_rows", [])
        if not rows:
            return
        self._log_text.configure(state="normal")
        self._log_text.delete("1.0", "end")
        for r in rows:
            line = (f"[{r.get('timestamp','')}]  "
                    f"Risk:{r.get('risk_score','?')} {r.get('risk_level','?')}"
                    f"  Alc:{r.get('alcohol_score','?')}"
                    f"  BAC:{r.get('bac','?')}"
                    f"  Spd:{r.get('speed_kmh','?')}"
                    f"  {r.get('intervention','')}\n")
            self._log_text.insert("end", line)
        self._log_text.see("end")
        self._log_text.configure(state="disabled")

    def _check_triggers(self):
        """Auto-trigger scheduled tests from session manager."""
        sm = self._st.get("session_mgr")
        if sm is None:
            return
        if sm.stability_test_due and not self._st.get("_stab_dialog_open"):
            self._st["_stab_dialog_open"] = True
            self._trigger_stability()
            self._st["_stab_dialog_open"] = False
        if sm.password_test_due and not self._st.get("_pass_dialog_open"):
            self._st["_pass_dialog_open"] = True
            self._trigger_password()
            self._st["_pass_dialog_open"] = False
