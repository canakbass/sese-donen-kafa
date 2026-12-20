"""Test koduna seri porttan komut gonderir, '#END'e kadar gelen satirlari yazar.
Kullanim: python kod/arduino_komut.py g [k] [s90] [l1] ...  (sirayla)
'k' kaydinin ham satirlari veri/arduino_test/kayit_<zaman>.csv dosyasina da yazilir.
"""
import sys
import time
from datetime import datetime
from pathlib import Path

import serial
from port import bul

BAUD = 500000
KOK = Path(__file__).resolve().parents[1]


def blok_oku(ser, zaman_asimi=15.0):
    satirlar, bitis = [], time.time() + zaman_asimi
    while time.time() < bitis:
        s = ser.readline().decode("ascii", errors="ignore").strip()
        if not s:
            continue
        if s == "#END":
            return satirlar
        satirlar.append(s)
    raise TimeoutError("Arduino cevap vermedi")


def main(komutlar):
    ser = serial.Serial(bul(), BAUD, timeout=0.5)
    time.sleep(2.0)
    ser.reset_input_buffer()
    for k in komutlar:
        ser.write(k.encode())
        if k == "k":
            print(">>> 6 saniyelik kayit BASLADI", flush=True)
        if k == "m":
            # canli izleme: satirlari geldikce yaz
            bitis = time.time() + 65
            while time.time() < bitis:
                s = ser.readline().decode("ascii", errors="ignore").strip()
                if s == "#END":
                    break
                if s:
                    print(s, flush=True)
            continue
        satirlar = blok_oku(ser)
        if k == "k":
            d = KOK / "veri" / "arduino_test"
            d.mkdir(parents=True, exist_ok=True)
            yol = d / f"kayit_{datetime.now():%H%M%S}.csv"
            yol.write_text("\n".join(satirlar) + "\n")
            veri = [s for s in satirlar if not s.startswith("#")]
            ust = [s for s in satirlar if s.startswith("#")]
            print("\n".join(ust))
            print(f"{len(veri)} blok -> {yol}")
        else:
            print("\n".join(satirlar))
    ser.close()


if __name__ == "__main__":
    main(sys.argv[1:] or ["g"])
