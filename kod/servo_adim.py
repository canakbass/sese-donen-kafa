"""Servoyu 10 derecelik adimlarla dondurur; her adimi ekrana yazar.
90 -> 180 (bir yon), 90'a don, 90 -> 0 (oteki yon), 90'a don.
Her adimda LED bir kez yanip soner. Adim basina ~2.5 s.
Kullanim: .venv/bin/python kod/servo_adim.py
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


print("Besleme (bos):", komut("v")[0].split("=")[1], "mV\n")
plan = ([90] + list(range(100, 181, 10)) + [90]
        + list(range(80, -1, -10)) + [90])
for i, aci in enumerate(plan, 1):
    cevap = komut(f"h{aci}")
    vmin = cevap[0].split("vcc_min_mV=")[1] if cevap else "?"
    print(f"adim {i:2d}: {aci:3d} derece   (servo donerken en dusuk besleme {vmin} mV)", flush=True)
    time.sleep(1.0)
komut("x")
print("\nBitti, servo birakildi.")
