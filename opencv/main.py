"""
Integrated Safety Monitoring System — main.py
===============================================
Phases:
  1. Session Setup (camera, modules)
  2. Pre-start password check
  3. Continuous loop:
       Frame → Behaviour → Alcohol Score
       BAC → Vehicle State → Risk Engine
       Session Manager (stability / password triggers)
       Hardware Sim + Logger

Usage:
  python main.py             # Full GUI
  python main.py --headless  # Console only
"""
import argparse
import sys
import os
import time
import threading

sys.path.insert(0, os.path.dirname(__file__))

from modules import (
    Camera, BehaviourDetector,
    BACSimulator, AlcoholScorer,
    VehicleMonitor, PasswordTest,
    RiskEngine, SessionManager,
    HardwareSimulator, SessionLogger,
    SerialBridge,
)


# ════════════════════════════════════════════════════════════════════════
#  Headless mode
# ════════════════════════════════════════════════════════════════════════
def run_headless():
    import cv2
    print("\n╔════════════════════════════════════════════╗")
    print("║   INTEGRATED SAFETY MONITORING — Console  ║")
    print("╚════════════════════════════════════════════╝\n")

    cam      = Camera(0)
    detector = BehaviourDetector()
    bac_sim  = BACSimulator()
    alc_scr  = AlcoholScorer()
    veh_mon  = VehicleMonitor()
    pt       = PasswordTest()
    risk_eng = RiskEngine()
    sm       = SessionManager()
    hw       = HardwareSimulator()
    logger   = SessionLogger()

    if not cam.start():
        print("[ERROR] Webcam not found.")
        return

    bac_sim.randomize()
    bac = bac_sim.get_bac()
    print(f"🍺 Simulated BAC: {bac:.3f} ({bac_sim.get_status_label()})")

    # Pre-start password
    pwd = pt.generate()
    print(f"\n🔑 Password test (6-8 chars, 17 sec limit): {pwd}")
    for _ in range(pt.max_attempts):
        try:
            ui = input(f"   Enter [{pt.remaining_attempts()} left]: ")
        except (KeyboardInterrupt, EOFError):
            cam.release(); return
        res = pt.validate(ui)
        if res == "PASS":  print("   ✅ PASS\n"); break
        elif res == "FAIL": print("   ❌ FAIL\n"); break
        print(f"   ❌ Wrong! {pt.remaining_attempts()} left.")

    sm.start()
    print("▶  Monitoring started — Ctrl+C to stop\n")

    N = 0
    try:
        while True:
            frame = cam.get_frame()
            if frame is None:
                time.sleep(0.02); continue

            br, annotated = detector.process_frame(frame)
            cv2.imshow("Safety Monitor [Q=quit]", annotated)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

            N += 1
            if N % 30 != 0:
                continue

            # Tick session
            tick = sm.tick()
            if tick.get("session_expired"):
                print("\n⏰ 1-hour session expired. Stopping.")
                break
            if tick.get("trigger_stability"):
                passed = br.score >= 60
                sm.record_stability(passed)
                print(f"[Stability test] {'PASS' if passed else 'FAIL'} (score={br.score})")
            if tick.get("trigger_password"):
                pwd2 = pt.generate()
                print(f"\n🔑 [Periodic Password] Type: {pwd2}")
                try:
                    ui2 = input("   Enter: ")
                    res2 = pt.validate(ui2)
                except (KeyboardInterrupt, EOFError):
                    res2 = "FAIL"
                sm.record_password(res2 == "PASS")
                print(f"   {'✅ PASS' if res2 == 'PASS' else '❌ FAIL'}\n")

            bac     = bac_sim.get_bac()
            alc_bd  = alc_scr.compute(bac, br)
            vs      = veh_mon.update()
            risk    = risk_eng.evaluate(
                alc_bd.total, sm.stability_passed,
                sm.password_passed, vs.is_controlled, vs.speed_zone
            )
            hw.execute(risk.risk_level, risk.intervention)
            logger.log(
                behaviour_score   = br.score,
                behaviour_flag    = br.flag,
                alcohol_score     = alc_bd.total,
                alcohol_label     = alc_bd.label,
                bac               = f"{bac:.3f}",
                bac_status        = bac_sim.get_status_label(),
                risk_score        = risk.risk_score,
                risk_level        = risk.risk_level,
                stability_passed  = sm.stability_passed,
                password_result   = str(sm.password_passed),
                speed_kmh         = f"{vs.speed:.1f}",
                speed_zone        = vs.speed_zone,
                vehicle_control   = vs.control_label,
                intervention      = risk.intervention,
                actions           = "|".join(risk.actions),
            )

    except KeyboardInterrupt:
        print("\n\nStopped.")
    finally:
        detector.close(); cam.release()
        cv2.destroyAllWindows()
        print("Log saved → logs/session_log.csv")


# ════════════════════════════════════════════════════════════════════════
#  GUI mode
# ════════════════════════════════════════════════════════════════════════
def run_gui():
    try:
        from gui import Dashboard
        from PIL import Image  # noqa
    except ImportError as e:
        print(f"[ERROR] GUI deps missing: {e}")
        sys.exit(1)

    import numpy as np
    import cv2

    # ── Shared state ────────────────────────────────────────────────────
    state: dict = {
        # I/O
        "running"           : False,
        "frame"             : None,
        # Behaviour
        "behaviour_result"  : None,
        # Alcohol
        "alcohol_breakdown" : None,
        # BAC
        "bac"               : 0.0,
        "bac_status"        : "SOBER",
        "bac_override"      : None,
        "bac_manual"        : False,
        # Vehicle
        "vehicle_state"     : None,
        "speed_override"    : 80.0,   # default demo speed (km/h) when no STM32
        "bad_driving"       : False,
        # Tests
        "password_test"     : None,
        "password_result"   : None,   # None = not tested
        "stability_passed"  : True,
        # Risk
        "risk_result"       : None,
        # Session
        "session_mgr"       : None,
        # Log
        "log_rows"          : [],
        # Bridge
        "bridge_connected"  : False,  # shown in dashboard
        # Dialog guards
        "_stab_dialog_open" : False,
        "_pass_dialog_open" : False,
    }

    # ── Module instances ────────────────────────────────────────────────
    cam      = Camera(0)
    detector = BehaviourDetector()
    bac_sim  = BACSimulator()
    alc_scr  = AlcoholScorer()
    veh_mon  = VehicleMonitor()
    pt       = PasswordTest()
    risk_eng = RiskEngine()
    sm       = SessionManager()
    hw       = HardwareSimulator()
    logger   = SessionLogger()
    bridge   = SerialBridge(port='COM12', baud=115200)
    bridge.start()   # silently disables itself if STM32 not connected
    state["bridge_connected"] = bridge.connected
    if not bridge.connected:
        print("[INFO] STM32 offline — running in DEMO mode (simulated 80 km/h)")

    bac_sim.randomize()
    state["bac"]            = bac_sim.get_bac()
    state["bac_status"]     = bac_sim.get_status_label()
    state["password_test"]  = pt
    state["session_mgr"]    = sm

    cam_ok = cam.start()
    if not cam_ok:
        print("[WARNING] Webcam unavailable — blank feed mode.")

    # ── Worker thread ────────────────────────────────────────────────────
    _stop = threading.Event()
    _N    = [0]
    LOG_EVERY = 30

    def _blank():
        f = np.zeros((480, 640, 3), dtype=np.uint8)
        cv2.putText(f, "No Camera", (200, 240),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.4, (70, 70, 70), 3)
        return f

    def worker():
        while not _stop.is_set():
            if not state["running"]:
                frame = cam.get_frame()
                if frame is None:
                    frame = _blank()
                br, annotated = detector.process_frame(frame)
                state["frame"]            = annotated
                state["behaviour_result"] = br
                time.sleep(0.08)
                continue

            # 1. Frame
            frame = cam.get_frame()
            if frame is None:
                frame = _blank()

            # 2. Behaviour
            br, annotated = detector.process_frame(frame)
            state["frame"]            = annotated
            state["behaviour_result"] = br

            # 3. BAC
            if state["bac_manual"] and state["bac_override"] is not None:
                bac_sim.set_bac(state["bac_override"])
            bac               = bac_sim.get_bac()
            state["bac"]       = bac
            state["bac_status"]= bac_sim.get_status_label()

            # 4. Alcohol score
            alc_bd = alc_scr.compute(bac, br)
            state["alcohol_breakdown"] = alc_bd

            # 5. Vehicle — speed source + immediate risk cap for display
            if bridge.connected:
                stm = bridge.get_status()
                stm_kmh = round((stm.get("pwm", 1000) / 1000.0) * 100.0, 1)
                # ★ FIX: Do NOT cap stm_kmh by prev_risk here.
                # That created a feedback loop:
                # SPEED_LIMIT:60 sent → STM32 PWM=600 → stm_kmh=60 → zone=MEDIUM
                # → risk still ALERT → SPEED_LIMIT:60 again forever.
                # Risk engine must see the REAL speed from STM32.
                state["speed_override"] = stm_kmh
                veh_mon.set_speed(stm_kmh)
            else:
                # DEMO mode: cap simulated speed by previous cycle's risk limit
                prev_risk = state.get("risk_result")
                demo_speed = state.get("speed_override", 80.0)
                if prev_risk and prev_risk.speed_limit is not None:
                    demo_speed = min(demo_speed, float(prev_risk.speed_limit))
                veh_mon.set_speed(demo_speed)
            state["bridge_connected"] = bridge.connected
            state["bridge_port"]      = bridge.port   # actual detected port
            veh_mon.set_bad_driving(state.get("bad_driving", False))
            vs = veh_mon.update()
            state["vehicle_state"] = vs

            # 6. Session tick
            if sm.is_active():
                tick = sm.tick()
                if tick.get("session_expired"):
                    state["running"] = False
                    print("\n⏰ 1-hour session expired.")

                # Stability auto-check (use score as proxy)
                if tick.get("trigger_stability"):
                    passed = br.score >= 60
                    sm.record_stability(passed)
                    state["stability_passed"] = passed

                # Sync password result from session manager
                state["stability_passed"] = sm.stability_passed
            else:
                sm.start() if state["running"] and not sm.is_active() else None

            # 7. Risk
            pwd_passed = None
            pr = state.get("password_result")
            if pr == "PASS":   pwd_passed = True
            elif pr == "FAIL": pwd_passed = False

            # ★ Use explicit bad_driving toggle for vehicle risk scoring.
            # vs.is_controlled is based on speed-variance noise which created
            # a permanent ALERT feedback loop:
            # noise → UNCONTROLLED(+3) → ALERT → limit 60 → STM32@60 → still noisy → stuck
            vehicle_controlled = not state.get("bad_driving", False)

            risk = risk_eng.evaluate(
                alc_bd.total,
                state["stability_passed"],
                pwd_passed,
                vehicle_controlled,
                vs.speed_zone,
            )
            state["risk_result"] = risk

            # 8. Serial bridge — throttled (max 1 cmd/sec) to prevent
            # UART spam that overflows STM32 RX buffer and causes disconnect.
            if bridge.connected:
                _now = time.time()
                _last_bridge_t = state.get("_last_bridge_t", 0.0)
                _last_bridge_cmd = state.get("_last_bridge_cmd", "")

                if risk.risk_level == 'CRITICAL':
                    _new_cmd = "BLOCK"
                elif risk.risk_level == 'NORMAL':
                    # ★ FIX: NORMAL risk → always ENGINE_OK regardless of
                    # speed_limit field (which may lag from a previous cycle).
                    _new_cmd = "ENGINE_OK"
                elif risk.speed_limit is not None:
                    _new_cmd = f"SPEED_LIMIT:{int(risk.speed_limit)}"
                else:
                    _new_cmd = "ENGINE_OK"

                # Only send if command changed OR 2 seconds have passed
                if _new_cmd != _last_bridge_cmd or (_now - _last_bridge_t) >= 2.0:
                    state["_last_bridge_t"]   = _now
                    state["_last_bridge_cmd"] = _new_cmd
                    if _new_cmd == "BLOCK":
                        bridge.send_block()
                    elif _new_cmd == "ENGINE_OK":
                        bridge.send_engine_ok()
                    else:
                        bridge.send_speed_limit(int(risk.speed_limit))

            # 9. Log + HW sim (throttled)
            _N[0] += 1
            if _N[0] % LOG_EVERY == 0:
                hw.execute(risk.risk_level, risk.intervention)
                logger.log(
                    behaviour_score  = br.score,
                    behaviour_flag   = br.flag,
                    alcohol_score    = alc_bd.total,
                    alcohol_label    = alc_bd.label,
                    bac              = f"{bac:.3f}",
                    bac_status       = bac_sim.get_status_label(),
                    risk_score       = risk.risk_score,
                    risk_level       = risk.risk_level,
                    stability_passed = sm.stability_passed,
                    password_result  = str(pr),
                    speed_kmh        = f"{vs.speed:.1f}",
                    speed_zone       = vs.speed_zone,
                    vehicle_control  = vs.control_label,
                    intervention     = risk.intervention,
                    actions          = "|".join(risk.actions),
                )
                state["log_rows"] = logger.read_last(8)

            time.sleep(0.01)

    t = threading.Thread(target=worker, daemon=True)
    t.start()

    # ── Dashboard ─────────────────────────────────────────────────────
    dash = Dashboard(state)

    def on_close():
        _stop.set()
        state["running"] = False
        time.sleep(0.2)
        bridge.stop()
        detector.close()
        cam.release()
        cv2.destroyAllWindows()
        dash.destroy()

    dash.protocol("WM_DELETE_WINDOW", on_close)
    dash.mainloop()


# ════════════════════════════════════════════════════════════════════════
def main():
    parser = argparse.ArgumentParser(prog="safety_monitor")
    parser.add_argument("--headless", action="store_true")
    parser.add_argument("--camera",   type=int, default=0)
    args = parser.parse_args()

    print()
    print("╔══════════════════════════════════════════════╗")
    print("║  🚗 INTEGRATED SAFETY MONITORING  v2.0       ║")
    print("╚══════════════════════════════════════════════╝")
    print()

    if args.headless:
        run_headless()
    else:
        run_gui()


if __name__ == "__main__":
    main()
