"""2) VERI TOPLAMA: ekran nereye gecip ne yapacagini soyler, gerisini kart kaydeder.

Her tur: 3 yon x (5 alkis + 5 islik) = 30 ses. Yonlerin sirasi her turda karisir; boylece
"once hep sol kaydedildi" gibi bir duzeni model yon sanamaz. 5 tur = 150 ses (yonerge: sinif basina
en az 40). Yarida kesilirse kaldigi yerden devam eder.
"""
import csv
import random
import sys
from datetime import datetime

from ortak import OZELLIK, PENCERE, SEED, TUR_YAZI, TURLER, VERI, YON_YAZI, YONLER, Kart, geri_say

TUR_SAYISI = 5
ADET = 5
MESAFE = [100, 50, 100, 50, 100]      # cm; model tek uzakliga alismasin
OLAYLAR, PENCERELER = VERI / "olaylar.csv", VERI / "pencereler.csv"
BASLIK = ["id", "zaman", "tur_no", "grup", "yon", "tur", "mesafe_cm", "kirpilan", "uzun"] + OZELLIK


def plan():
    r = random.Random(SEED)
    for t in range(TUR_SAYISI):
        sira = YONLER[:]
        r.shuffle(sira)
        for y in sira:
            yield t + 1, y, MESAFE[t % len(MESAFE)]


def oku():
    if not OLAYLAR.exists():
        return []
    with open(OLAYLAR, newline="") as f:
        return list(csv.DictReader(f))


def ekle(yol, baslik, satirlar):
    yeni = not yol.exists()
    with open(yol, "a", newline="") as f:
        w = csv.writer(f)
        if yeni:
            w.writerow(baslik)
        w.writerows(satirlar)


def grup_al(k, yon, tur):
    """ADET ses toplar; (oznitelik, pencere) listesi."""
    print(f"\n  LED iki kez yanınca {ADET} kez {TUR_YAZI[tur]}. Her sesten sonra LED bir kez yanıp söner; onu görünce sıradakini yap.")
    geri_say("hazırlan", 5 if tur == "alkis" else 3)
    k.isaret()
    alinan = []
    while len(alinan) < ADET:
        o = k.olay(15)
        if o is None:
            print("    duyamadım, biraz daha güçlü dene")
            continue
        p = k.pencere()
        if p is None:
            continue
        alinan.append((o, p))
        uyari = "  (tavana vurdu)" if o["kirpilan"] > 2 else ""
        uyari += "  (çok uzun, ortam gürültülü mü?)" if o["uzun"] else ""
        print(f"    {len(alinan)}/{ADET}  {TUR_YAZI[tur].lower()}  süre {o['sure_ms']:.0f} ms, gürültünün {o['seviye_db']:.0f} dB üstünde{uyari}", flush=True)
    return alinan


def kaydet(alinan, t, yon, tur, cm):
    ilk = max((int(r["id"]) for r in oku()), default=0) + 1
    zaman = datetime.now().isoformat(timespec="seconds")
    ekle(PENCERELER, ["id"] + [f"sol_{i}" for i in range(PENCERE)] + [f"sag_{i}" for i in range(PENCERE)],
         [[ilk + i] + p for i, (_, p) in enumerate(alinan)])
    ekle(OLAYLAR, BASLIK,
         [[ilk + i, zaman, t, f"{t}_{yon}_{tur}", yon, tur, cm, o["kirpilan"], o["uzun"]] + [o[a] for a in OZELLIK]
          for i, (o, _) in enumerate(alinan)])


def main():
    VERI.mkdir(parents=True, exist_ok=True)
    k = Kart("T")
    adimlar = list(plan())
    print(f"\nToplam {len(adimlar)} durak, her durakta {ADET} alkış + {ADET} ıslık. Ctrl+C ile ara verebilirsin.")
    for no, (t, yon, cm) in enumerate(adimlar, 1):
        var = {r["grup"] for r in oku()}
        eksik = [tur for tur in TURLER if f"{t}_{yon}_{tur}" not in var]
        if not eksik:
            continue
        print(f"\n=== DURAK {no}/{len(adimlar)}:  {YON_YAZI[yon]} taraf,  {cm} cm uzakta ===")
        input("  Enter'a bas, yerine geç: ")
        for tur in eksik:
            while True:
                alinan = grup_al(k, yon, tur)
                if input("  Enter = kaydet, t = bu beşliyi tekrarla: ").strip().lower() != "t":
                    break
            kaydet(alinan, t, yon, tur, cm)
    k.kapat()
    print(f"\nBitti: {len(oku())} ses kaydedildi -> {OLAYLAR}\nSırada 3) Eğitim var.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nAra verildi; kaydedilen beşliler duruyor, tekrar açınca kaldığı yerden devam eder.")
        sys.exit(0)
