"""Arduino kayit oturumu: kafa_kayit yaziliminin 10 ms blok akisini dosyaya yazar.
Kullanim: python kod/arduino_kayit.py <oturum_adi> [hedef_olay=25]
  or. python kod/arduino_kayit.py 1_sol_alkis
Cikti: veri/arduino/<oturum_adi>/bloklar.csv  (+ meta.txt)
Kayit sirasinda bulunan olaylar canli sayilir (telefonla ayni esikler: taban+15 dB basla,
taban+9 dB bit). Hedef sayiya ulasip 2 s sessizlik olunca kendiliginden durur; Ctrl+C ile de durur.
Kesin olay ayirma sonradan kod/arduino_olaylar.py ile yapilir.
Arduino ikili paket gonderir (bicim: arduino/kafa_kayit/kafa_kayit.ino basligi); burada
cozulup okunabilir CSV satirlarina cevrilir. Toplam baytı tutmayan paket atlanir ve sayilir.
"""
import struct
import sys
import time
from collections import deque
from datetime import datetime
from pathlib import Path

import numpy as np
import serial
from port import bul

KOK = Path(__file__).resolve().parents[1]
# canli sayim esikleri (yalniz geri bildirim; kesin ayirma arduino_olaylar.py). KY-038 telefondan
# cok daha az duyarli: normal alkis 1 m.de tabanin ~12 dB ustunde kaldi (12 Aralik deneme_3).
CANLI_BASLA_DB = 10
CANLI_BITIR_DB = 4
SAG_KAYMA_DB = 0.0   # yalniz canli gosterge icin (yeni mikrofon cifti; on oturumundan sonra guncellenecek)
PAKET = struct.Struct("<IHhhIIHHhhhhHHhhB")      # A5 5A sonrasi
SUTUNLAR = ("t_ms,n,pkSol,pkSag,rmsSol,rmsSag,zcSol,zcSag,onSol,onSag,tpSol,tpSag,"
            "dSol,dSag,d0Sol,d0Sag")


def paketler(ser, sayac):
    """Seri akistan cozulmus paketleri uretir: (blok, n, pk0, pk1, rms0, rms1, ...)."""
    tampon = bytearray()
    while True:
        tampon += ser.read(max(1, ser.in_waiting))
        while True:
            i = tampon.find(b"\xa5\x5a")
            if i < 0 or len(tampon) - i - 2 < PAKET.size:
                if i > 0:
                    del tampon[:i]
                break
            govde = bytes(tampon[i + 2:i + 2 + PAKET.size])
            if sum(govde[:-1]) & 0xFF != govde[-1]:
                sayac["bozuk"] += 1
                del tampon[:i + 1]
                continue
            del tampon[:i + 2 + PAKET.size]
            yield PAKET.unpack(govde)


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    ad = sys.argv[1]
    hedef = int(sys.argv[2]) if len(sys.argv) > 2 else 25
    klasor = KOK / "veri" / "arduino" / ad
    if (klasor / "bloklar.csv").exists():
        sys.exit(f"{klasor}/bloklar.csv zaten var; silmeden ya da baska ad vermeden yazmam.")
    klasor.mkdir(parents=True, exist_ok=True)

    ser = serial.Serial(bul(), 500000, timeout=1)
    bitis = time.time() + 6
    while time.time() < bitis:
        if ser.readline().decode("ascii", errors="ignore").startswith("#HAZIR"):
            break
    else:
        sys.exit("Arduino'dan #HAZIR gelmedi (kafa_kayit yazilimi yuklu mu?)")
    ser.write(b"b")
    baslangic = datetime.now()
    print(f">>> KAYIT BASLADI: {ad}  (hedef {hedef} olay; Ctrl+C ile durdur)", flush=True)

    satirlar, son_db = ["#COLS=" + SUTUNLAR], deque(maxlen=300)
    sayac = {"bozuk": 0}
    olay, icinde, sessiz_blok, son_olay_bitti, onceki_blok = 0, False, 0, None, -1
    try:
        for (blok, n, pk0, pk1, q0, q1, z0, z1, on0, on1, tp0, tp1,
             d0, d1, f0, f1, _) in paketler(ser, sayac):
            if n == 0:
                continue
            if onceki_blok >= 0 and blok != onceki_blok + 1:
                sayac["kayip"] = sayac.get("kayip", 0) + blok - onceki_blok - 1
            onceki_blok = blok
            r0, r1 = (q0 / n) ** 0.5, (q1 / n) ** 0.5
            satirlar.append(f"{blok * 10},{n},{pk0},{pk1},{r0:.2f},{r1:.2f},{z0},{z1},"
                            f"{on0},{on1},{tp0},{tp1},{d0},{d1},{f0},{f1}")
            db = 20 * np.log10(max(((r0 ** 2 + r1 ** 2) / 2) ** 0.5, 1e-3))
            son_db.append(db)
            if len(son_db) < 100:          # ilk 1 s: taban oturuyor
                continue
            taban = float(np.median(son_db))
            if not icinde and db > taban + CANLI_BASLA_DB:
                icinde, sessiz_blok = True, 0
                olay += 1
                t_olay, tepe_db, en_sol, en_sag = blok / 100, db - taban, 0, 0
            if icinde:
                tepe_db = max(tepe_db, db - taban)
                en_sol, en_sag = max(en_sol, pk0), max(en_sag, pk1)
                sessiz_blok = sessiz_blok + 1 if db < taban + CANLI_BITIR_DB else 0
                if sessiz_blok >= 25:      # 0.25 s sessizlik -> olay bitti
                    icinde, son_olay_bitti = False, time.time()
                    # sag mikrofon ~6 dB az duyarli: on yonden gelen ses sol-sag = +6.2 dB
                    # (12 Aralik, 5_on_alkis medyani); "esit" bu kaymaya gore
                    oran = 20 * np.log10(max(en_sol, 1) / max(en_sag, 1)) - SAG_KAYMA_DB
                    hangi = "SOL tarafi" if oran > 3 else "SAG tarafi" if oran < -3 else "orta"
                    print(f"  olay {olay:2d}  t={t_olay:5.1f} s  +{tepe_db:4.1f} dB   "
                          f"tepe sol={en_sol:4d} sag={en_sag:4d}  -> {hangi}", flush=True)
            if olay >= hedef and not icinde and son_olay_bitti and time.time() - son_olay_bitti > 2:
                break
    except KeyboardInterrupt:
        print("\n(durduruldu)")
    ser.write(b"q")
    time.sleep(0.3)
    ser.close()
    veri = [s for s in satirlar if not s.startswith("#")]
    (klasor / "bloklar.csv").write_text("\n".join(satirlar) + "\n")
    (klasor / "meta.txt").write_text(
        f"oturum={ad}\nbaslangic={baslangic:%Y-%m-%d %H:%M:%S}\nblok={len(veri)}\n"
        f"canli_olay_sayisi={olay}\nbozuk_paket={sayac['bozuk']}\n"
        f"kayip_blok={sayac.get('kayip', 0)}\nyazilim=arduino/kafa_kayit\n")
    print(f"{len(veri)} blok ({len(veri) / 100:.1f} s), canli sayim {olay} olay, "
          f"bozuk paket {sayac['bozuk']}, kayip blok {sayac.get('kayip', 0)} -> {klasor}")


if __name__ == "__main__":
    main()
