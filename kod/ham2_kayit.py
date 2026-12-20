"""HAM iki kanal kayit (kafa_kayit yazilimi, 'r' komutu): her ornek cifti (sol, sag) kaydedilir.
Kullanim: python kod/ham2_kayit.py <oturum_adi> [hedef_olay=25]
Cikti: veri/arduino_ham/<oturum_adi>/ham.npy  (N x 2, uint16: sol, sag)
       veri/arduino_ham/<oturum_adi>/cerceve.npy (cerceve basina: no, micros)  + meta.txt
Canli: her ses olayinda bir satir (algilandi mi gorulsun diye); hedefe ulasip 2 s sessizlik
olunca durur, Ctrl+C ile de durur. Analiz: kod/ham2_olaylar.py
"""
import sys
import time
from collections import deque
from datetime import datetime
from pathlib import Path

import numpy as np
import serial
from port import bul

KOK = Path(__file__).resolve().parents[1]
CIFT = 64                           # cerceve basina ornek cifti
GOVDE = 6 + CIFT * 4                # baslik (A5 5A sonrasi 6 bayt) + veri


def cerceveler(ser, sayac):
    tampon = bytearray()
    while True:
        tampon += ser.read(max(1, ser.in_waiting))
        while True:
            i = tampon.find(b"\xa5\x5a")
            if i < 0 or len(tampon) - i - 2 < GOVDE:
                if i > 0:
                    del tampon[:i]
                break
            g = bytes(tampon[i + 2:i + 2 + GOVDE])
            # bir sonraki baslik da gelmisse dogrudan kontrol: arada fazla/eksik bayt yok mu
            if len(tampon) - i - 2 >= GOVDE + 2 and tampon[i + 2 + GOVDE:i + 4 + GOVDE] != b"\xa5\x5a":
                sayac["bozuk"] += 1
                del tampon[:i + 1]
                continue
            del tampon[:i + 2 + GOVDE]
            no = int.from_bytes(g[0:2], "little")
            t = int.from_bytes(g[2:6], "little")
            x = np.frombuffer(g[6:], dtype="<u2").reshape(CIFT, 2)
            if x.max() > 1023:
                sayac["bozuk"] += 1
                continue
            yield no, t, x


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    ad = sys.argv[1]
    hedef = int(sys.argv[2]) if len(sys.argv) > 2 else 25
    klasor = KOK / "veri" / "arduino_ham" / ad
    if (klasor / "ham.npy").exists():
        sys.exit(f"{klasor}/ham.npy zaten var; silmeden ya da baska ad vermeden yazmam.")
    klasor.mkdir(parents=True, exist_ok=True)
    ser = serial.Serial(bul(), 500000, timeout=1)
    bitis = time.time() + 6
    while time.time() < bitis:
        if ser.readline().decode("ascii", errors="ignore").startswith("#HAZIR"):
            break
    else:
        sys.exit("Arduino'dan #HAZIR gelmedi (kafa_kayit yazilimi yuklu mu?)")
    ser.write(b"r")
    baslangic = datetime.now()
    print(f">>> HAM KAYIT BASLADI: {ad}  (hedef {hedef} olay; Ctrl+C ile durdur)", flush=True)

    parcalar, basliklar = [], []
    sayac = {"bozuk": 0, "kayip": 0}
    dc = None
    son_pk = deque(maxlen=300)
    olay, icinde, sessiz, son_bitis, onceki = 0, False, 0, None, None
    try:
        for no, t, x in cerceveler(ser, sayac):
            if onceki is not None and no != (onceki + 1) & 0xFFFF:
                sayac["kayip"] += (no - onceki - 1) & 0xFFFF
            onceki = no
            parcalar.append(x)
            basliklar.append((no, t))
            xf = x.astype(float)
            dc = xf.mean(0) if dc is None else dc + (xf.mean(0) - dc) / 16
            pk = np.abs(xf - dc).max(0)          # sol, sag
            m = pk.max()
            son_pk.append(m)
            if len(son_pk) < 100:
                continue
            esik = max(4 * np.median(son_pk), 14)
            if not icinde and m >= esik:
                icinde, sessiz, olay = True, 0, olay + 1
                en = pk.copy()
                t_olay = len(parcalar) * CIFT / 6150
            elif icinde:
                en = np.maximum(en, pk)
                sessiz = sessiz + 1 if m < esik / 2 else 0
                if sessiz >= 25:
                    icinde, son_bitis = False, time.time()
                    print(f"  olay {olay:2d}  t={t_olay:5.1f} s  tepe sol={en[0]:4.0f} sag={en[1]:4.0f}",
                          flush=True)
            if olay >= hedef and not icinde and son_bitis and time.time() - son_bitis > 2:
                break
    except KeyboardInterrupt:
        print("\n(durduruldu)")
    ser.write(b"q")
    time.sleep(0.3)
    ser.close()
    ham = np.concatenate(parcalar) if parcalar else np.zeros((0, 2), np.uint16)
    np.save(klasor / "ham.npy", ham.astype(np.uint16))
    np.save(klasor / "cerceve.npy", np.array(basliklar, dtype=np.int64))
    b = np.array(basliklar, dtype=np.int64)
    if len(b) > 1:
        dt = np.diff(b[:, 1]) & 0xFFFFFFFF
        cift_us = float(np.median(dt)) / CIFT
    else:
        cift_us = float("nan")
    (klasor / "meta.txt").write_text(
        f"oturum={ad}\nbaslangic={baslangic:%Y-%m-%d %H:%M:%S}\nornek_cifti={len(ham)}\n"
        f"cift_us={cift_us:.2f}\ncanli_olay_sayisi={olay}\nbozuk_cerceve={sayac['bozuk']}\n"
        f"kayip_cerceve={sayac['kayip']}\nyazilim=arduino/kafa_kayit (r)\n")
    print(f"{len(ham)} cift ({len(ham) * cift_us / 1e6:.1f} s, cift {cift_us:.1f} us), olay {olay}, "
          f"bozuk {sayac['bozuk']}, kayip {sayac['kayip']} -> {klasor}")


if __name__ == "__main__":
    main()
