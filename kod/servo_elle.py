"""Servoyu elle kontrol: yazdigin aciya gider ve orada tutar.
Kullanim: .venv/bin/python kod/servo_elle.py
  0-180 arasi bir sayi yaz + Enter -> servo o aciya gider
  q + Enter -> servo birakilir, program kapanir
"""
import time

import serial
from port import bul

s = serial.Serial(bul(), 500000, timeout=1)
time.sleep(2.0)
s.reset_input_buffer()


def komut(k):
    s.write((k + "\n").encode())
    cevap, t = [], time.time()
    while time.time() - t < 5:
        satir = s.readline().decode(errors="ignore").strip()
        if satir == "#END":
            break
        if satir:
            cevap.append(satir)
    return cevap


print("Servo elle kontrol. 0-180 arasi aci yaz, cikmak icin q.")
while True:
    g = input("aci> ").strip().lower()
    if g in ("q", "x", "cik"):
        komut("x")
        print("Servo birakildi.")
        break
    if not g.isdigit() or not 0 <= int(g) <= 180:
        print("  0 ile 180 arasi bir sayi yaz.")
        continue
    cevap = komut(f"h{g}")
    print("  ", cevap[0] if cevap else "cevap yok")
