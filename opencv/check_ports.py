import serial.tools.list_ports

ports = list(serial.tools.list_ports.comports())
if not ports:
    print("❌ No serial ports found — check USB cable & drivers!")
else:
    print(f"Found {len(ports)} port(s):\n")
    for p in ports:
        vid = hex(p.vid) if p.vid else "None"
        pid = hex(p.pid) if p.pid else "None"
        is_stm = (p.vid == 0x0483)
        tag = "  ← ⭐ STM32 DETECTED!" if is_stm else ""
        print(f"  PORT : {p.device}")
        print(f"  DESC : {p.description}")
        print(f"  MFR  : {p.manufacturer}")
        print(f"  VID  : {vid}  PID: {pid}{tag}")
        print()
