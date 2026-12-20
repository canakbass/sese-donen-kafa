"""Dinleme modu: ses algilaninca Arduino'daki LED yanar, her ses olayinin ozeti yazilir.
Kullanim: python kod/dinle.py [esik] [sol|sag]
  esik: 20 ms tepe-tepe, varsayilan 60 (sessiz ortam ~25)
  sol / sag: yalniz o mikrofonu dinler, LED yalniz ona gore yanar, canli seviye cubugu akar
Durdurmak icin Ctrl+C.
"""
import sys
import time

import serial
from port import bul

arg = sys.argv[1:]
taraf = {"sol": 1, "sag": 2, "sağ": 2}.get(next((a for a in arg if not a.isdigit()), ""), 0)
esik = next((a for a in arg if a.isdigit()), "60")
ser = serial.Serial(bul(), 500000, timeout=0.5)
time.sleep(2.0)
ser.reset_input_buffer()
ser.write(f"a{esik},{taraf}\n".encode())
print("Dinliyorum (Ctrl+C ile dur)...", flush=True)
try:
    while True:
        s = ser.readline().decode("ascii", errors="ignore").strip()
        if s == "#END":
            break
        if s:
            print(s, flush=True)
except KeyboardInterrupt:
    ser.write(b"q")
    time.sleep(0.3)
    print("\ndurduruldu")
ser.close()
