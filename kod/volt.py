"""Sadece A0 ve A1 voltajini ekranda gosterir. Cikis: Ctrl+C"""
import subprocess
import sys
from pathlib import Path

import serial

import port

KOK = Path(__file__).resolve().parents[1]
p = port.bul()
print("Arduino'ya yükleniyor...")
r = subprocess.run(["arduino-cli", "compile", "--upload", "-p", p, "-b", "arduino:avr:uno", str(KOK / "arduino" / "volt")],
                   capture_output=True, text=True)
if r.returncode:
    sys.exit("Yüklenemedi:\n" + (r.stderr or r.stdout)[-1000:])
print("Hazır. Çıkış: Ctrl+C\n")
s = serial.Serial(p, 115200, timeout=1)
try:
    while True:
        satir = s.readline().decode("ascii", "replace").strip()
        if satir.startswith("A0"):
            print("\r  " + satir + "   ", end="", flush=True)
except KeyboardInterrupt:
    print()
except serial.SerialException:
    print("\n\nBağlantı koptu: port başka bir programda da açık olabilir. Onu kapatıp tekrar çalıştır.")
