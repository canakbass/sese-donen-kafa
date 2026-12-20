"""Kafayi elle yonlendirme. Acilista baslangic ayari yapar: once tam sola, sonra ortaya.
  0 = SOL   1 = ORTA   2 = SAG       (yumusak gider, varinca birakir)
  aNN   = NN derece (0 sol .. 180 sag, kalibrasyona gore)
  uNNNN = NNNN mikrosaniye darbe (kalibrasyon: kafanin gercek uclarini bulmak icin)
  e     = baslangic ayarini tekrarla      q = cikis
Kullanim: python kod/kafa.py
"""
import time

import serial
from port import bul

KONUM = {"0": ("y0", "SOL"), "1": ("y90", "ORTA"), "2": ("y180", "SAG")}


def gonder(ser, komut):
    ser.write(komut.encode())
    bitis = time.time() + 15
    while time.time() < bitis:
        s = ser.readline().decode("ascii", errors="ignore").strip()
        if s == "#END":
            return
        if s.startswith("#KAFA"):
            alan = dict(p.split("=") for p in s.split()[1:])
            print(f"   vardi: {alan['us']} us, {int(alan['sure_ms']) / 1000:.1f} s, "
                  f"en dusuk besleme {int(alan['vcc_min_mV']) / 1000:.2f} V", flush=True)
    print("   (cevap gelmedi)")


ser = serial.Serial(bul(), 500000, timeout=0.5)
bitis = time.time() + 4
while time.time() < bitis:                       # Uno yeniden basliyor, #HAZIR'i bekle
    if ser.readline().decode("ascii", errors="ignore").startswith("#HAZIR"):
        break
print("Baslangic ayari: once SOL, sonra ORTA...", flush=True)
gonder(ser, "e")
print("0 = SOL   1 = ORTA   2 = SAG   aNN = derece   uNNNN = mikrosaniye   e = ayar   q = cikis")
try:
    while True:
        g = input("> ").strip().lower()
        if g == "q":
            break
        if g in KONUM:
            komut, ad = KONUM[g]
        elif g == "e":
            komut, ad = "e", "baslangic ayari"
        elif g[:1] == "a" and g[1:].isdigit() and 0 <= int(g[1:]) <= 180:
            komut, ad = f"y{g[1:]}", f"{g[1:]} derece"
        elif g[:1] == "u" and g[1:].isdigit() and 400 <= int(g[1:]) <= 2600:
            komut, ad = f"u{g[1:]}", f"{g[1:]} us"
        else:
            print("0, 1, 2, aNN, uNNNN (400-2600), e ya da q yaz")
            continue
        print(f"-> {ad} gidiyor...", flush=True)
        gonder(ser, komut)
except (KeyboardInterrupt, EOFError):
    pass
ser.close()
