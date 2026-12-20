"""3) EGITIM: siddet + zaman + ses bicimi hepsi modele verilir, neye bakacagini model secer.

Yapilanlar: agac ile kucuk sinir agini karsilastir -> iyisini sec -> oznitelik gruplarini cikararak
hangisi ise yariyor bak -> telefon modelini Arduino verisinde dene -> model.h yaz -> karta yukle ->
10 ornekte Python = Arduino mu bak.

Dogrulama: her seferinde bir TUR (kayit turu) tamamen disarida birakilir; ayarlar yalniz kalan
turlarda secilir. Kural (onceden konuldu): sinir agi agactan en az 3 puan iyi degilse agac secilir.
"""
import json
import os
import sys
import warnings
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.exceptions import ConvergenceWarning
from sklearn.metrics import accuracy_score, confusion_matrix
from sklearn.model_selection import GridSearchCV, GroupKFold, LeaveOneGroupOut, StratifiedKFold, cross_val_predict
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier, export_text

from ortak import BICIM, KOK, MODEL_H, OZELLIK, SEED, SIDDET, SONUC, TURLER, VERI, YONLER, ZAMAN, Kart, yukle

warnings.filterwarnings("ignore", category=ConvergenceWarning)
PAY = 0.03
HEDEFLER = {"yon": YONLER, "tur": TURLER}
TAHMIN = Path(os.environ.get("KAFA_TAHMIN", KOK / "defter" / "01_once_tahmin.md"))
_rapor = []


def yaz(*a):
    s = " ".join(map(str, a))
    print(s, flush=True)
    _rapor.append(s)


def adaylar():
    return {
        "agac": (DecisionTreeClassifier(random_state=SEED),
                 {"max_depth": [2, 3, 4, 5, 6], "min_samples_leaf": [2, 5]}),
        "sinir_agi": (make_pipeline(StandardScaler(), MLPClassifier((8,), activation="relu", solver="lbfgs",
                                                                    max_iter=800, random_state=SEED)),
                      {"mlpclassifier__alpha": [0.1, 1.0, 10.0]}),
    }


def ara(ad, n_grup):
    m, izgara = adaylar()[ad]
    return GridSearchCV(m, izgara, cv=GroupKFold(min(4, n_grup)))


def disarida_tur(ad, X, y, g):
    """Ic ice dogrulama: disarida birakilan turun tahminleri."""
    t = np.empty(len(y), dtype=object)
    for a, b in LeaveOneGroupOut().split(X, y, g):
        t[b] = ara(ad, len(set(g[a]))).fit(X.iloc[a], y[a], groups=g[a]).predict(X.iloc[b])
    return t


def matris(y, t, adlar):
    return pd.DataFrame(confusion_matrix(y, t, labels=adlar), index=[f"gerçek {a}" for a in adlar], columns=adlar)


def once_tahmin():
    metin = TAHMIN.read_text() if TAHMIN.exists() else ""
    if "### Arduino — tür" in metin:
        return
    print("\nEğitimden ÖNCE senin tahminin lazım (yönerge istiyor). İki kısa soru:")
    a = input("  Arduino verisiyle alkış/ıslık ayrımı yüzde kaç doğru olur? ").strip()
    b = input("  Alkışı ıslıktan en iyi ne ayırır (süre / seviye / tepe / frekans)? ").strip()
    if not a or not b:
        sys.exit("Tahmin yazılmadan eğitim başlamıyor; tekrar çalıştırıp iki soruyu da cevapla.")
    with open(TAHMIN, "a") as f:
        f.write(f"\n### Arduino — tür (alkış/ıslık)\n\nYazıldığı an: {datetime.now():%d.%m.%Y %H:%M} — bu model henüz "
                f"eğitilmedi.\n\n| Soru | Tahminim |\n|---|---|\n| Arduino alkış/ıslık doğruluğu | {a} |\n"
                f"| Alkış/ıslık için en önemli öznitelik | {b} |\n")


# ---------- modeli C koduna cevir ----------
def sayi(v):
    s = f"{float(v):.9g}"
    return s + ("" if any(c in s for c in ".en") else ".0") + "f"


def agac_c(m, adlar, isim):
    t = m.tree_

    def dal(i, gir):
        b = "  " * gir
        if t.children_left[i] < 0:
            return f"{b}return {adlar.index(m.classes_[int(np.argmax(t.value[i][0]))])};\n"
        # sklearn float32 degeri double esikle karsilastirir; esigi float'a ASAGI yuvarla
        e = np.float32(t.threshold[i])
        if float(e) > t.threshold[i]:
            e = np.nextafter(e, np.float32(-np.inf))
        return (f"{b}if (f[{t.feature[i]}] <= {sayi(e)}) {{   // {OZELLIK[t.feature[i]]}\n" + dal(t.children_left[i], gir + 1)
                + f"{b}}}\n" + dal(t.children_right[i], gir))
    return f"static uint8_t {isim}Tahmin(const float *f) {{\n{dal(0, 1)}}}\n"


def ag_c(m, adlar, isim):
    o, n = m[0], m[-1]
    W1, W2 = n.coefs_
    b1, b2 = n.intercepts_
    c = len(b2)

    def dizi(ad, v):
        return f"static const float {isim}_{ad}[] PROGMEM = {{{', '.join(sayi(x) for x in np.ravel(v))}}};\n"
    s = dizi("ORT", o.mean_) + dizi("SAPMA", o.scale_) + dizi("W1", W1.T) + dizi("B1", b1) + dizi("W2", W2.T) + dizi("B2", b2)
    s += f"static uint8_t {isim}Tahmin(const float *f) {{\n  float h[{len(b1)}];\n"
    s += f"""  for (uint8_t j = 0; j < {len(b1)}; j++) {{
    float t = pgm_read_float({isim}_B1 + j);
    for (uint8_t i = 0; i < {len(o.mean_)}; i++)
      t += pgm_read_float({isim}_W1 + j * {len(o.mean_)} + i) * (f[i] - pgm_read_float({isim}_ORT + i)) / pgm_read_float({isim}_SAPMA + i);
    h[j] = t > 0 ? t : 0;                              // ReLU
  }}
  float c[{c}];
  for (uint8_t k = 0; k < {c}; k++) {{
    c[k] = pgm_read_float({isim}_B2 + k);
    for (uint8_t j = 0; j < {len(b1)}; j++) c[k] += pgm_read_float({isim}_W2 + k * {len(b1)} + j) * h[j];
  }}
"""
    sira = [adlar.index(k) for k in n.classes_]
    if c == 1:                                        # iki sinif: tek cikis, isaretine bak
        return s + f"  return c[0] > 0 ? {sira[1]} : {sira[0]};\n}}\n"
    s += f"  uint8_t en = 0;\n  for (uint8_t k = 1; k < {c}; k++) if (c[k] > c[en]) en = k;\n"
    return s + f"  static const uint8_t SINIF[] = {{{', '.join(map(str, sira))}}};\n  return SINIF[en];\n}}\n"


def main():
    yol = VERI / "olaylar.csv"
    if not yol.exists():
        sys.exit("Henüz kayıt yok. Önce 2) Veri toplama.")
    d = pd.read_csv(yol)
    g = d["tur_no"].to_numpy()
    if len(set(g)) < 3:
        sys.exit(f"En az 3 tam tur lazım, şu an {len(set(g))} var. 2) Veri toplama'ya devam et.")
    once_tahmin()
    SONUC.mkdir(parents=True, exist_ok=True)
    X = d[OZELLIK].astype("float32")
    yaz(f"\n{len(d)} ses, {len(set(g))} tur | yön: {d.yon.value_counts().to_dict()} | tür: {d.tur.value_counts().to_dict()}")
    if min(d.yon.value_counts().min(), d.tur.value_counts().min()) < 40:
        yaz("UYARI: sınıf başına 40'tan az kayıt var; yönerge en az 40 istiyor.")
    if (d.kirpilan > 2).mean() > 0.2:
        yaz(f"NOT: seslerin %{100 * (d.kirpilan > 2).mean():.0f}'i tavana vurmuş.")

    modeller, kod, ozet = {}, "", {"tarih": f"{datetime.now():%Y-%m-%d %H:%M}", "ses": len(d), "turlar": len(set(g))}
    for hedef, adlar in HEDEFLER.items():
        y = d[hedef].to_numpy()
        sans = pd.Series(y).value_counts(normalize=True).max()
        yaz(f"\n================ {'YÖN' if hedef == 'yon' else 'TÜR'}  (şans: %{100 * sans:.0f}) ================")
        dog = {}
        for ad in adaylar():
            t = disarida_tur(ad, X, y, g)
            dog[ad] = accuracy_score(y, t)
            yaz(f"\n{ad}: görülmemiş turda doğruluk %{100 * dog[ad]:.1f}\n{matris(y, t, adlar).to_string()}")
        sec = "sinir_agi" if dog["sinir_agi"] >= dog["agac"] + PAY else "agac"
        son = ara(sec, len(set(g))).fit(X, y, groups=g)
        yaz(f"\nSeçilen: {sec}  ayar: {son.best_params_}")

        yaz("\nHangi bilgi işe yarıyor? (aynı yöntem, aynı doğrulama)")
        gruplar = {"şiddet farkı": SIDDET, "zaman farkı": ZAMAN, "ses biçimi": BICIM}
        cikar = {}
        for ad, s in gruplar.items():
            yalniz = accuracy_score(y, disarida_tur(sec, X[s], y, g))
            eksik = accuracy_score(y, disarida_tur(sec, X.drop(columns=s), y, g))
            cikar[ad] = {"yalniz": yalniz, "cikarinca": eksik}
            yaz(f"  {ad:13s} yalnız bu: %{100 * yalniz:5.1f}    bu çıkarılınca: %{100 * eksik:5.1f}")
        m = son.best_estimator_
        modeller[hedef] = m
        kod += (agac_c if sec == "agac" else ag_c)(m, adlar, hedef) + "\n"
        if sec == "agac":
            yaz("\nAğaç:\n" + export_text(m, feature_names=OZELLIK, decimals=2))
        ozet[hedef] = {"dogruluk": dog, "secilen": sec, "ayar": son.best_params_, "grup_cikarma": cikar, "sans": sans}

    # ---- telefon modeli Arduino verisinde ----
    tel = pd.read_csv(KOK / "veri" / "telefon_olaylar.csv")
    yaz("\n================ TELEFON MODELİ -> ARDUINO VERİSİ ================")
    for hedef in HEDEFLER:
        m = DecisionTreeClassifier(max_depth=3, random_state=SEED)
        ic = accuracy_score(tel[hedef], cross_val_predict(m, tel[BICIM], tel[hedef], cv=StratifiedKFold(5, shuffle=True, random_state=SEED)))
        dis = accuracy_score(d[hedef], m.fit(tel[BICIM], tel[hedef]).predict(d[BICIM]))
        yaz(f"  {hedef}: telefonda %{100 * ic:.1f}  ->  Arduino verisinde %{100 * dis:.1f}")
        ozet[hedef]["telefon"] = {"telefonda": ic, "arduinoda": dis}

    esik = float(d["seviye_db"].min()) - 1.0
    MODEL_H.write_text(f"""// kod/egit.py yazdi ({ozet['tarih']}, {len(d)} ses). Elle degistirme.
// Oznitelik sirasi: {', '.join(OZELLIK)}
#pragma once
#define MODEL_VAR 1
const float MIN_SEVIYE_DB = {sayi(esik)};   // egitimdeki en zayif sesten de zayifsa karar verme

{kod}""")
    (SONUC / "egitim_raporu.txt").write_text("\n".join(_rapor) + "\n")
    (SONUC / "egitim_ozeti.json").write_text(json.dumps(ozet, ensure_ascii=False, indent=1, default=float))

    # ---- kart ----
    print()
    if "--kartsiz" in sys.argv:
        print("Kart adımı atlandı (--kartsiz).")
        return
    yukle()
    k = Kart()
    ornek = d.groupby(["yon", "tur"]).sample(2, random_state=SEED).sample(10, random_state=SEED)
    P = {h: modeller[h].predict(ornek[OZELLIK].astype("float32")) for h in HEDEFLER}
    satir = []
    print("10 örnek, Python ve Arduino kararı:")
    for i, (_, r) in enumerate(ornek.iterrows()):
        a = k.siniflandir(r[OZELLIK])
        p = [P["yon"][i], P["tur"][i]]
        satir.append([r["id"], *p, *a, p == a])
        print(f"  ses {r['id']:>3}:  Python {p[0]:>3} {p[1]}   Arduino {a[0]:>3} {a[1]}   {'aynı' if p == a else 'FARKLI'}", flush=True)
    k.kapat()
    t = pd.DataFrame(satir, columns=["id", "python_yon", "python_tur", "arduino_yon", "arduino_tur", "ayni"])
    t.to_csv(SONUC / "parite_10_ornek.csv", index=False)
    print(f"Aynı karar: {t.ayni.sum()}/10\n\nModel kartta. Sırada 4) Saha testi var.")


if __name__ == "__main__":
    main()
