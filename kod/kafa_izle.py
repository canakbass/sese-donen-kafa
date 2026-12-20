"""kafa_don yazilimi calisirken olaylari ekrana yazar ve veri/saha/izle_<zaman>.csv'ye kaydeder.
Kullanim: python kod/kafa_izle.py     (Ctrl+C ile dur). Kafa bilgisayarsiz da calisir;
bu betik yalniz kayit ve elle izleme icin.
"""
import time
from datetime import datetime
from pathlib import Path

import serial
from port import bul

KOK = Path(__file__).resolve().parents[1]
yol = KOK / "veri" / "saha" / f"izle_{datetime.now():%Y%m%d_%H%M%S}.csv"
yol.parent.mkdir(parents=True, exist_ok=True)
ser = serial.Serial(bul(), 500000, timeout=1)
satirlar = []
try:
    with open(yol, "w") as f:
        while True:
            s = ser.readline().decode("ascii", errors="ignore").strip()
            if not s:
                continue
            f.write(s + "\n"); f.flush()
            if s.startswith("#COLS"):
                continue
            if s.startswith("#"):
                print(s, flush=True)
                continue
            no, sure, t0, t1, e0, e1, fark, _, karar = s.split(",")
            print(f"olay {no:>3}: fark_db = {float(fark):6.2f}  (tepe sol {t0}, sag {t1})  -> {karar}",
                  flush=True)
except KeyboardInterrupt:
    print(f"\nkayit: {yol}")
ser.close()
