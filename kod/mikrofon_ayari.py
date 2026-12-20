"""1) MIKROFON AYARI: alkista ve islikta iki mikrofonun sesi ne kadar iyi duydugunu soyler.

Iki mikrofonun ESIT olmasi gerekmez; model aradaki sabit farki kendisi ogrenir.
Bu mikrofonlarin gurultusu sivri: sessizken de ara ara tepe yapar. Bu yuzden alkis, sessizligin
TEPESIYLE; islik, sessizligin ORTALAMA gucuyle karsilastirilir.
Olcum referansini (1.1 V ya da 5 V) program secer. Cikis: Ctrl+C
"""
import csv
import math
import statistics
import time
from collections import deque
from datetime import datetime

from ortak import VERI, Kart

KISIK_KAT = 5          # alkisin tepesi sessizlik tepesinin 5 katindan azsa: cok kisik
ISLIK_DB = 6           # islik: ortalama guc sessizligin en az 6 dB ustunde
SIVRI = 6              # tepe / ortalama: alkis sivri (>= 6), islik duz
BASLIK = ["zaman", "ref", "olay", "sol_mv", "sag_mv", "sol_sessiz_tepe_mv", "sag_sessiz_tepe_mv",
          "sol_sessiz_rms_mv", "sag_sessiz_rms_mv", "sol_tepe_mv", "sag_tepe_mv", "sol_rms_mv", "sag_rms_mv",
          "sol_kirpilan", "sag_kirpilan"]


def ayir(r):
    p = r.split(",")
    try:
        return [float(x) for x in p[1:]] if p[0] == "L" and len(p) == 9 else None
    except ValueError:
        return None


def alkis_karar(kat, kirp):
    if kirp > 2:
        return "TAVANA VURUYOR -> potu biraz kıs"
    if kat < KISIK_KAT:
        return "ÇOK KISIK -> potu biraz aç"
    return "İYİ"


def islik_karar(db):
    return "duymuyor" if db < ISLIK_DB else "duyuyor" if db < 12 else "İYİ"


def dosya_ac():
    VERI.mkdir(parents=True, exist_ok=True)
    yol = VERI / "mikrofon_ayari.csv"
    if yol.exists():
        with open(yol) as f:
            if f.readline().strip().split(",") != BASLIK:      # eski bicim: kenara al
                yol.rename(VERI / f"mikrofon_ayari_eski_{datetime.now():%H%M%S}.csv")
    yeni = not yol.exists()
    fh = open(yol, "a", newline="")
    w = csv.writer(fh)
    if yeni:
        w.writerow(BASLIK)
    return fh, w


def main():
    k = Kart()
    ref = 5 if "ref=5" in k.kip("L") else 1
    fh, w = dosya_ac()
    print("\nÖnce 3 saniye sessiz dur (sessizlik ölçülüyor). Sonra 1 metreden ALKIŞLA, sonra uzun ISLIK çal.")
    print("Potu çevirirken 'seviye' sayısı oynar; hangi yön açıyor oradan görürsün. Çıkış: Ctrl+C\n")
    sessiz = [deque(maxlen=15), deque(maxlen=15)]          # sessiz satirlarin (tepe, rms) degerleri
    bolum, iyi, degis, son_yazi = None, 0, 0, 0.0

    def kaydet(olay, dc, st, sr, tepe, rms, kirp, mv):
        w.writerow([datetime.now().isoformat(timespec="seconds"), ref, olay]
                   + [round(x * mv, 1) for x in (*dc, *st, *sr, *tepe, *rms)] + [int(x) for x in kirp])
        fh.flush()

    try:
        while True:
            v = ayir(k.satir())
            if not v:
                continue
            dc, rms, tepe, kirp = v[0:2], v[2:4], v[4:6], v[6:8]
            mv = (5000 if ref == 5 else 1100) / 1024
            # referans secimi: ikisi de 0.75 V altindaysa 1.1 V daha ince olcer
            istenen = 1 if max(dc) * mv < 750 else 5 if max(dc) * mv > 850 else ref
            degis = degis + 1 if istenen != ref else 0
            if degis >= 5:
                ref, degis = istenen, 0
                k.s.write(f"R{ref}".encode())
                k.bekle("#HAZIR")
                sessiz, bolum = [deque(maxlen=15), deque(maxlen=15)], None
                print("\n  (ölçüm aralığı değişti, sessizlik yeniden ölçülüyor)")
                continue
            if len(sessiz[0]) < 10:                               # ilk 2 saniye: yalniz sessizlik
                for i in (0, 1):
                    sessiz[i].append((tepe[i], rms[i]))
                if len(sessiz[0]) == 10:
                    print("  Sessizlik ölçüldü, başlayabilirsin.\n")
                continue
            st = [max(statistics.median(t for t, _ in sessiz[i]), 1.0) for i in (0, 1)]
            sr = [max(statistics.median(r for _, r in sessiz[i]), 0.3) for i in (0, 1)]

            etkin = any(tepe[i] > 3 * st[i] or rms[i] > 2 * sr[i] for i in (0, 1))
            if etkin:                            # ses suruyor: satirlari biriktir
                if bolum is None:
                    bolum = {"tepe": [0, 0], "rms": [0, 0], "kirp": [0, 0]}
                for i in (0, 1):
                    bolum["tepe"][i] = max(bolum["tepe"][i], tepe[i])
                    bolum["rms"][i] = max(bolum["rms"][i], rms[i])
                    bolum["kirp"][i] += kirp[i]
                continue
            if bolum:                            # ses bitti: alkis mi islik mi?
                bt, br, bk = bolum["tepe"], bolum["rms"], bolum["kirp"]
                bolum = None
                sivri = max(bt[i] / max(br[i], 0.3) for i in (0, 1))
                if sivri >= SIVRI:
                    kat = [bt[i] / st[i] for i in (0, 1)]
                    s = [alkis_karar(kat[i], bk[i]) for i in (0, 1)]
                    print(f"\r  ALKIŞ   SOL: {s[0]} (sessizliğin {kat[0]:.0f} katı)   |   "
                          f"SAĞ: {s[1]} (sessizliğin {kat[1]:.0f} katı)" + " " * 10)
                    kaydet("alkis", dc, st, sr, bt, br, bk, mv)
                    iyi = iyi + 1 if s[0] == s[1] == "İYİ" else 0
                    if iyi == 3:
                        print("\n  >>> ALKIŞTA ÜST ÜSTE 3 KEZ İYİ. Şimdi bir de uzun ıslık çal. <<<\n")
                else:
                    db = [20 * math.log10(max(br[i], 0.3) / sr[i]) for i in (0, 1)]
                    print(f"\r  ISLIK   SOL: {islik_karar(db[0])} (+{db[0]:.0f} dB)   |   "
                          f"SAĞ: {islik_karar(db[1])} (+{db[1]:.0f} dB)" + " " * 20)
                    kaydet("islik", dc, st, sr, bt, br, bk, mv)
                continue
            for i in (0, 1):
                sessiz[i].append((tepe[i], rms[i]))
            if time.time() - son_yazi > 0.4:
                son_yazi = time.time()
                print(f"\r  seviye  sol {dc[0] * mv:5.0f} mV   sağ {dc[1] * mv:5.0f} mV", end="   ", flush=True)
    except KeyboardInterrupt:
        print("\nÇıkıldı.")
    fh.close()
    k.kapat()


if __name__ == "__main__":
    main()
