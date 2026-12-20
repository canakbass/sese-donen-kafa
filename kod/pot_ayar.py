"""KY-038 pot ayari: iki mikrofonun duyarliligini canli gosterir (kafa_kayit yazilimi, 'p').
Kullanim: python kod/pot_ayar.py      (Ctrl+C ile dur)
Sabit bir ses kaynagi (telefonda ton ureteci, ~1000 Hz) mikrofona sabit uzakliktayken
potu yavasca cevir; 'rms' en buyuk oldugu konumu bul. dc = sessizdeki cikis seviyesi (0-1023).
"""
import math
import time

import serial
from port import bul


def cubuk(rms):
    # 0.5 -> 0 dB; her # = 2 dB (rms 1 -> 3#, 10 -> 13#, 100 -> 23#)
    db = 20 * math.log10(max(rms, 0.5) / 0.5)
    return "#" * int(db / 2)


ser = serial.Serial(bul(), 500000, timeout=1)
bitis = time.time() + 6
while time.time() < bitis:
    if ser.readline().decode("ascii", errors="ignore").startswith("#HAZIR"):
        break
ser.write(b"p")
print("        dc   rms   tepe")
try:
    while True:
        s = ser.readline().decode("ascii", errors="ignore").strip()
        if not s.startswith("P,"):
            continue
        _, d0, d1, r0, r1, p0, p1 = s.split(",")
        r0, r1 = float(r0), float(r1)
        print(f"SOL {d0:>5} {r0:6.2f} {p0:>4}  {cubuk(r0):<26}| SAG {d1:>5} {r1:6.2f} {p1:>4}  {cubuk(r1)}",
              flush=True)
except KeyboardInterrupt:
    ser.write(b"q")
    print("\ndurduruldu")
ser.close()
