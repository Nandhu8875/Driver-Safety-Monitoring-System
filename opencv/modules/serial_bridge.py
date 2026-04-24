"""
serial_bridge.py
================
Python ↔ STM32 UART bridge for Driver Safety Monitoring System.

Usage:
    from modules.serial_bridge import SerialBridge
    bridge = SerialBridge(port='COM12', baud=115200)
    bridge.start()

    # Send commands to STM32:
    bridge.send_engine_ok()
    bridge.send_block()
    bridge.send_pass_fail()
    bridge.send_instability()
    bridge.send_speed_limit(60)

    # Read STM32 status:
    status = bridge.get_status()
    # returns: {'bac': 0, 'risk': 'NORMAL', 'pwm': 1000}
"""

import serial
import serial.tools.list_ports
import threading
import time
import logging

logger = logging.getLogger(__name__)


class SerialBridge:
    # STM32 native USB VID (STMicroelectronics)
    _STM32_VID = 0x0483
    # Common USB-Serial converter VIDs used on STM32 boards:
    #   0x1A86 = CH340/CH341 (Blue Pill clone boards)
    #   0x10C4 = CP2102/CP2104 (Silicon Labs)
    #   0x0403 = FTDI FT232
    _SERIAL_VIDS = {0x0483, 0x1A86, 0x10C4, 0x0403}
    # Keywords for description/manufacturer fallback matching
    _STM32_KEYWORDS = ['stm', 'stlink', 'st-link', 'cdc', 'virtual com',
                       'nucleo', 'ch340', 'ch341', 'cp210', 'ft232']

    def __init__(self, port='COM12', baud=115200):
        self.port      = port          # preferred / last-known port
        self.baud      = baud
        self._ser      = None
        self._running  = False
        self._thread   = None
        self._status   = {'bac': 0, 'risk': 'NORMAL', 'pwm': 1000}
        self._lock     = threading.Lock()
        self.connected = False

    # ── Auto-detect STM32 COM port ───────────────────────────
    def _find_stm32_port(self) -> str | None:
        """
        Scan all serial ports and return the most likely STM32 port.
        Priority:
          1. Configured self.port if it exists in the system
          2. Port with STM32 VID (0x0483)
          3. Port whose description/manufacturer contains STM keywords
        Returns None if nothing found.
        """
        available = list(serial.tools.list_ports.comports())
        available_names = [p.device for p in available]

        # Check if the configured port is available
        if self.port in available_names:
            return self.port

        # Scan by VID / keywords
        for p in available:
            if p.vid in self._SERIAL_VIDS:   # covers STM32 + CH340 + CP2102 + FTDI
                return p.device
            desc = ' '.join(filter(None, [
                p.description or '', p.manufacturer or ''
            ])).lower()
            if any(k in desc for k in self._STM32_KEYWORDS):
                return p.device

        # Nothing found — print helpful list
        if available:
            ports_str = ', '.join(p.device for p in available)
            print(f"[Bridge] Available ports: {ports_str}")
            print(f"[Bridge] Hint: set port= to one of the above")
        else:
            print("[Bridge] No serial ports found. Check USB cable & drivers.")
        return None

    # ── Connect ──────────────────────────────────────────────
    def start(self):
        found = self._find_stm32_port()
        if found is None:
            print(f"[Bridge] STM32 not found — DEMO mode active")
            self.connected = False
            # Start background thread for auto-reconnect
            self._running = True
            self._thread  = threading.Thread(
                target=self._read_loop, daemon=True
            )
            self._thread.start()
            return
        try:
            self.port = found   # update to detected port
            self._ser = serial.Serial(
                port=self.port,
                baudrate=self.baud,
                timeout=1
            )
            self._running  = True
            self.connected = True
            self._thread   = threading.Thread(
                target=self._read_loop, daemon=True
            )
            self._thread.start()
            logger.info(f"SerialBridge connected on {self.port}")
            print(f"[Bridge] Connected → {self.port} @ {self.baud}")
        except (serial.SerialException, OSError) as e:
            logger.error(f"SerialBridge failed: {e}")
            print(f"[Bridge] ERROR: {e}  (STM32 not connected — bridge disabled)")
            self.connected = False

    def stop(self):
        self._running  = False
        self.connected = False
        if self._ser and self._ser.is_open:
            self._ser.close()
        print("[Bridge] Disconnected")

    # ── Background read loop (with disconnect detection + auto-reconnect) ──
    def _read_loop(self):
        _reconnect_interval = 3.0
        _last_reconnect     = 0.0
        _disconnect_logged  = False   # spam guard

        while self._running:
            # ── Not connected: try to reconnect every 3 s ──
            if not self.connected:
                _disconnect_logged = False
                now = time.time()
                if now - _last_reconnect >= _reconnect_interval:
                    _last_reconnect = now
                    found = self._find_stm32_port()   # auto-detect port
                    if found:
                        try:
                            if self._ser and self._ser.is_open:
                                self._ser.close()
                            self.port = found   # update port
                            self._ser = serial.Serial(
                                port=self.port, baudrate=self.baud, timeout=1
                            )
                            self.connected = True
                            print(f"[Bridge] Reconnected \u2192 {self.port}")
                            logger.info(f"SerialBridge reconnected on {self.port}")
                        except (serial.SerialException, OSError):
                            pass   # still not available, retry later
                time.sleep(0.2)
                continue

            # ── Connected: read incoming data ──
            try:
                if self._ser and self._ser.in_waiting:
                    line = self._ser.readline().decode('utf-8', errors='ignore').strip()
                    if line.startswith("STATUS:"):
                        self._parse_status(line)

            except (serial.SerialException, OSError) as e:
                # Covers SerialException AND Windows PermissionError (err 13)
                # on USB pull / device reset
                self.connected = False
                if not _disconnect_logged:
                    _disconnect_logged = True
                    logger.warning(f"[Bridge] Device disconnected: {e}")
                    print(f"[Bridge] \u26a0 STM32 disconnected \u2014 switching to DEMO mode")
                try:
                    if self._ser and self._ser.is_open:
                        self._ser.close()
                except Exception:
                    pass

            except Exception as e:
                logger.warning(f"Read error: {e}")

            time.sleep(0.05)

    def _parse_status(self, line):
        # FORMAT: STATUS:BAC=123,RISK=NORMAL,PWM=1000
        try:
            parts = line.replace("STATUS:", "").split(",")
            data  = {}
            for p in parts:
                k, v = p.split("=")
                data[k.strip()] = v.strip()
            with self._lock:
                self._status = {
                    'bac':  int(data.get('BAC', 0)),
                    'risk': data.get('RISK', 'NORMAL'),
                    'pwm':  int(data.get('PWM', 1000))
                }
        except Exception as e:
            logger.warning(f"Parse error: {e}")

    # ── Get latest STM32 status ──────────────────────────────
    def get_status(self):
        with self._lock:
            return dict(self._status)

    # ── Send commands ────────────────────────────────────────
    def _send(self, cmd: str):
        if not self.connected:
            return
        try:
            if self._ser and self._ser.is_open:
                self._ser.write((cmd + '\n').encode('utf-8'))
                logger.debug(f"Sent: {cmd}")
        except (serial.SerialException, OSError) as e:
            # Covers SerialException AND Windows PermissionError on write
            if self.connected:   # log only first time
                self.connected = False
                logger.error(f"[Bridge] Send failed \u2014 device disconnected: {e}")
                print(f"[Bridge] \u26a0 Send failed \u2014 switching to DEMO mode")
        except Exception as e:
            logger.error(f"Send error: {e}")

    def send_engine_ok(self):
        """NORMAL — clear all flags, full speed allowed"""
        self._send("CMD:ENGINE_OK")
        print("[Bridge] → ENGINE_OK")

    def send_block(self):
        """CRITICAL — motor stop immediately"""
        self._send("CMD:BLOCK")
        print("[Bridge] → BLOCK")

    def send_pass_fail(self):
        """Password test failed — cap at 60 km/h"""
        self._send("CMD:PASS_FAIL")
        print("[Bridge] → PASS_FAIL")

    def send_instability(self):
        """Jerky driving — 180s recovery, cap at 84 km/h"""
        self._send("CMD:INSTABILITY")
        print("[Bridge] → INSTABILITY")

    def send_speed_limit(self, kmh: int):
        """Direct speed cap — 0 to 120 km/h"""
        kmh = max(0, min(120, int(kmh)))
        self._send(f"CMD:SPEED_LIMIT:{kmh}")
        print(f"[Bridge] → SPEED_LIMIT:{kmh}")

    # ── risk_engine.py integration helper ───────────────────
    def apply_risk(self, risk_level: str, password_passed, instability: bool):
        """
        Call this from main.py every monitoring cycle.

        risk_level     : 'NORMAL' | 'ALERT' | 'HIGH' | 'CRITICAL'
        password_passed: True | False | None (None = not yet tested)
        instability    : True if driver is currently unstable or in 3-min recovery window
        """
        if not self.connected:
            return

        if risk_level == 'CRITICAL':
            self.send_block()

        elif risk_level == 'HIGH':
            self.send_speed_limit(30)

        elif risk_level == 'ALERT':
            if password_passed is False:
                self.send_pass_fail()
            elif instability:
                self.send_instability()
            else:
                self.send_speed_limit(60)

        else:  # NORMAL
            if (password_passed is None or password_passed) and not instability:
                self.send_engine_ok()
