"""Arduino'nun bagli oldugu seri portu bulur (ttyACM0, ttyACM1 ... degisebilir)."""
import os
import sys

import serial.tools.list_ports


def bul():
    if os.environ.get("KAFA_PORT"):      # kartsiz deneme (test/)
        return os.environ["KAFA_PORT"]
    portlar = list(serial.tools.list_ports.comports())
    for p in portlar:
        if p.vid in (0x2341, 0x2A03, 0x1A86):  # Arduino orijinal / klon CH340
            return p.device
    for p in portlar:
        if "ACM" in p.device or "USB" in p.device:
            return p.device
    sys.exit("Arduino bulunamadi. USB kablosu takili mi?")
