"""Servoyu surekli uctan uca dondurur (0 -> 180 -> 0 ...).
Durdurmak icin Ctrl+C: servo ortaya (90) gelir ve birakilir.
Kullanim: .venv/bin/python kod/servo_uctan_uca.py
"""
import time

import serial
from port import bul

s = serial.Serial(bul(), 500000, timeout=0.5)
time.sleep(2.0)
s.reset_input_buffer()
s.write(b"w")
print("Servo uctan uca donuyor. Durdurmak icin Ctrl+C.")
try:
    while True:
        satir = s.readline().decode(errors="ignore").strip()
        if satir:
            print(satir, flush=True)
except KeyboardInterrupt:
    s.write(b"q")
    t = time.time()
    while time.time() - t < 3:
        satir = s.readline().decode(errors="ignore").strip()
        if satir == "#END":
            break
    print("\nDurdu: servo ortada (90) ve birakildi.")
