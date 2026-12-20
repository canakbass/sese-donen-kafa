"""Tek mikrofondan 3 s ham kayit alir (12.5 kHz), kaydeder ve kisa bir analiz yazar.
Kullanim: python kod/ham_kayit.py [sol|sag]
Cikti: veri/arduino_test/ham_<taraf>_<zaman>.npy ve 50 ms pencerelerde en guclu frekans.
"""
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import serial
from port import bul

KOK = Path(__file__).resolve().parents[1]
taraf = "sag" if any(a in ("sag", "sağ") for a in sys.argv[1:]) else "sol"

ser = serial.Serial(bul(), 500000, timeout=5)
time.sleep(2.0)
ser.reset_input_buffer()
ser.write(f"z{2 if taraf == 'sag' else 1}".encode())
bas = ser.readline().decode("ascii", errors="ignore").strip()
alan = dict(p.split("=") for p in bas.split()[1:])
n, dt = int(alan["n"]), int(alan["dt_us"])
print(">>> 3 saniyelik ham kayit BASLADI (", taraf.upper(), ")", flush=True)
ham = ser.read(2 * n)
ser.readline(); ser.readline()  # satir sonu + #END
ser.close()
if len(ham) != 2 * n:
    sys.exit(f"eksik veri: {len(ham)} / {2 * n} bayt")
x = np.frombuffer(ham, dtype="<u2").astype(float)
fs = 1e6 / dt
yol = KOK / "veri" / "arduino_test" / f"ham_{taraf}_{datetime.now():%H%M%S}.npy"
np.save(yol, x)
print(f"{n} ornek, {fs:.0f} Hz -> {yol}")

x = x - np.median(x)
w = int(0.05 * fs)                       # 50 ms pencere
f = np.fft.rfftfreq(w, 1 / fs)
bant = (f >= 400) & (f <= 5000)
pen = np.hanning(w)
print("  t(s)   pp   rms   en_guclu_frek  ton/gurultu")
for i in range(0, n - w + 1, w):
    p = x[i:i + w]
    S = np.abs(np.fft.rfft(p * pen)) ** 2
    Sb = S[bant]
    k = Sb.argmax()
    ton = Sb[k] / np.median(Sb)          # tepe / bant medyani: saf ton icin buyuk
    print(f"{i / fs:5.2f} {p.max() - p.min():5.0f} {p.std():5.1f} {f[bant][k]:8.0f} Hz {ton:9.0f}")
