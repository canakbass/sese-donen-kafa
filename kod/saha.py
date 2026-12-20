"""4) SAHA TESTI: egitilmis model kartta calisirken 24 YENI deneme (6 durum x 4, karisik sira).

Karari kart verir, kafayi kart dondurur; bilgisayar yalniz ne yapacagini soyler ve sonucu yazar.
Duyulmayan ses yanlis sayilir.
"""
import csv
import random
import sys
from datetime import datetime

from ortak import OZELLIK, SONUC, TUR_YAZI, TURLER, YON_YAZI, YONLER, Kart, geri_say

TEKRAR = 4


def tablo(baslik, adlar, satirlar, g, t):
    sutun = adlar + (["duyulmadi"] if any(s[t] not in adlar for s in satirlar) else [])
    print(f"\n{baslik} (satır: gerçek, sütun: kartın kararı)")
    print(" " * 9 + "".join(f"{a:>11}" for a in sutun))
    for a in adlar:
        sira = [s for s in satirlar if s[g] == a]
        print(f"{a:>9}" + "".join(f"{sum((s[t] if s[t] in adlar else 'duyulmadi') == b for s in sira):>11}" for b in sutun))


def main():
    SONUC.mkdir(parents=True, exist_ok=True)
    k = Kart()
    k.s.write(b"D")
    if "model=1" not in k.bekle("#HAZIR"):
        sys.exit("Kartta henüz model yok. Önce 3) Eğitim.")
    dosya = SONUC / f"saha_{datetime.now():%Y%m%d_%H%M%S}.csv"
    denemeler = [(y, t) for y in YONLER for t in TURLER] * TEKRAR
    random.SystemRandom().shuffle(denemeler)
    cm = input("Kaç cm uzaktan deneyeceksin? [100]: ").strip() or "100"
    satirlar = []
    baslik = ["deneme", "zaman", "mesafe_cm", "yon", "tur", "yon_tahmin", "tur_tahmin"] + OZELLIK
    with open(dosya, "w", newline="") as f:
        w = csv.DictWriter(f, baslik)
        w.writeheader()
        try:
            for i, (yon, tur) in enumerate(denemeler, 1):
                k.kip("L")                                    # yer degistirirken karar verme
                print(f"\n{i}/{len(denemeler)}:  {YON_YAZI[yon]} taraftan  {TUR_YAZI[tur]}")
                geri_say("yerine geç", 6)
                k.kip("K")
                k.isaret()
                print("  ŞİMDİ", flush=True)
                o = k.olay(15) or {"yon_tahmin": "duyulmadi", "tur_tahmin": "duyulmadi"}
                if o["yon_tahmin"] == "zayif":
                    o["tur_tahmin"] = "zayif"
                s = {**o, "deneme": i, "zaman": datetime.now().isoformat(timespec="seconds"),
                     "mesafe_cm": cm, "yon": yon, "tur": tur}
                s = {a: s.get(a, "") for a in baslik}
                satirlar.append(s)
                w.writerow(s)
                f.flush()
                print(f"  kart: {s['yon_tahmin']} {s['tur_tahmin']}   yön {'DOĞRU' if s['yon_tahmin'] == yon else 'yanlış'},"
                      f" tür {'DOĞRU' if s['tur_tahmin'] == tur else 'yanlış'}", flush=True)
                if s["yon_tahmin"] in YONLER:
                    k.bekle("#DINLIYOR", 15)
        except KeyboardInterrupt:
            print("\nYarıda kesildi.")
    k.kapat()
    n = len(satirlar)
    if not n:
        return
    yd = sum(s["yon"] == s["yon_tahmin"] for s in satirlar)
    td = sum(s["tur"] == s["tur_tahmin"] for s in satirlar)
    iki = sum(s["yon"] == s["yon_tahmin"] and s["tur"] == s["tur_tahmin"] for s in satirlar)
    print(f"\nSAHA SONUCU ({n} deneme): yön {yd}/{n} = %{100 * yd / n:.0f},  tür {td}/{n} = %{100 * td / n:.0f},  ikisi birden {iki}/{n}")
    tablo("YÖN", YONLER, satirlar, "yon", "yon_tahmin")
    tablo("TÜR", TURLER, satirlar, "tur", "tur_tahmin")
    print(f"\nKayıt: {dosya}")
    if n < 20:
        print("Yönerge en az 20 deneme istiyor; bir kez daha çalıştır.")


if __name__ == "__main__":
    main()
