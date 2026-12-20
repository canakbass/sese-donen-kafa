"""Saha testi: kafa_don calisirken yonlendirmeli, etiketli deneme.
Program her denemede nereden alkislanacagini RASTGELE soyler (tohum 68 + zaman degil:
sira dosyaya yazilir), kafanin kararini kaydeder, sonunda karisiklik tablosunu yazar.
Kullanim: python kod/saha_testi.py [deneme_sayisi=21]
Cikti: veri/saha/saha_<zaman>.csv
"""
import random
import sys
import time
from datetime import datetime
from pathlib import Path

import pandas as pd
import serial
from port import bul

KOK = Path(__file__).resolve().parents[1]
YONLER = ["sol", "on", "sag"]
n = int(sys.argv[1]) if len(sys.argv) > 1 else 21

sira = (YONLER * ((n + 2) // 3))[:n]
random.Random(68).shuffle(sira)          # her yonden esit, karisik sira (tohum: ogrenci no)

ser = serial.Serial(bul(), 500000, timeout=0.5)
bitis = time.time() + 8
while time.time() < bitis:
    if ser.readline().decode("ascii", errors="ignore").startswith("#HAZIR"):
        break
time.sleep(0.5)
ser.reset_input_buffer()
print(f"Saha testi: {n} deneme. Her seferinde soylenen isaretten (50 cm) bir TOK alkis yap.\n")
kayit = []
try:
    for i, gercek in enumerate(sira, 1):
        print(f"[{i:2d}/{n}]  >>> {gercek.upper():3s} tarafindan alkisla ...", end=" ", flush=True)
        while True:
            s = ser.readline().decode("ascii", errors="ignore").strip()
            if s and s[0].isdigit():
                break
        no, sure, t0, t1, e0, e1, fark, fark_tum, karar = s.split(",")
        karar = karar.lower()
        print(f"kafa: {karar.upper():3s} (fark {float(fark):5.1f} dB)  {'DOGRU' if karar == gercek else 'yanlis'}",
              flush=True)
        kayit.append(dict(deneme=i, gercek=gercek, karar=karar, fark_db=float(fark),
                          fark_tum_db=float(fark_tum), sure_ms=int(sure), tepe_sol=int(t0), tepe_sag=int(t1)))
        # kafa donup geri gelene kadar bekle (dinleme yok), sonra bir sonraki
        time.sleep(1.7 if karar == "on" else 4.0)   # kafa_don: don+bak+don+dc ~3.8 s; ON ~1.5 s
        ser.reset_input_buffer()
except KeyboardInterrupt:
    print("\n(yarida kesildi)")
ser.close()
if kayit:
    d = pd.DataFrame(kayit)
    yol = KOK / "veri" / "saha" / f"saha_{datetime.now():%Y%m%d_%H%M%S}.csv"
    d.to_csv(yol, index=False)
    print(f"\nDogruluk: {(d.gercek == d.karar).mean():.3f}  ({(d.gercek == d.karar).sum()}/{len(d)})")
    print(pd.crosstab(d.gercek, d.karar, rownames=["gercek"], colnames=["kafa"]).reindex(
        index=YONLER, columns=YONLER, fill_value=0).to_string())
    print(f"-> {yol}")
