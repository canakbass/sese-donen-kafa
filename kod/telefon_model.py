"""Adim 1: telefon verisiyle ilk kucuk modeller (karar agaci).

Iki ayri model:
  - tur: alkis / islik
  - yon: sol / sag / on
Degerlendirme: 5 katli tabakali capraz dogrulama (her olay bir kez test edilir).
Yon icin ek kontrol: alkislarla egit -> isliklarda test et (ve tersi). Ayni oturumun
kosullarini ezberleyen bir model bu testte cokar.
"""
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, confusion_matrix
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.tree import DecisionTreeClassifier, export_text

KOK = Path(__file__).resolve().parents[1]
SEED = 68  # ogrenci no son iki hane

# Arduino'da da ayni formulle hesaplanabilecek oznitelikler
ORTAK = ["sure_ms", "seviye_db", "ort_seviye_db", "tepe_faktor", "zcr_hz"]
# yalniz telefonda (FFT) olanlar
TELEFON_EK = ["fft_frek_hz", "fft_frek_std"]


def cv_degerlendir(X, y, derinlik, etiketler):
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)
    model = DecisionTreeClassifier(max_depth=derinlik, random_state=SEED)
    tahmin = cross_val_predict(model, X, y, cv=cv)
    acc = accuracy_score(y, tahmin)
    cm = pd.DataFrame(confusion_matrix(y, tahmin, labels=etiketler),
                      index=[f"gercek_{e}" for e in etiketler],
                      columns=[f"tahmin_{e}" for e in etiketler])
    model.fit(X, y)
    onem = pd.Series(model.feature_importances_, index=X.columns).sort_values(ascending=False)
    return acc, cm, model, onem


def main():
    d = pd.read_csv(KOK / "veri" / "telefon_olaylar.csv")
    print(f"{len(d)} olay | tur: {d.tur.value_counts().to_dict()} | yon: {d.yon.value_counts().to_dict()}\n")

    # ---- tur modeli ----
    for ad, cols in [("ortak oznitelikler", ORTAK), ("ortak + FFT", ORTAK + TELEFON_EK)]:
        acc, cm, model, onem = cv_degerlendir(d[cols], d["tur"], 3, ["alkis", "islik"])
        print(f"TUR  [{ad}]  dogruluk = {acc:.3f}")
        print(cm.to_string()); print("onem:", onem[onem > 0].round(3).to_dict())
        print(export_text(model, feature_names=cols, decimals=1)); print()

    # ---- yon modeli ----
    yonler = ["sol", "on", "sag"]
    for ad, cols in [("ortak oznitelikler", ORTAK), ("ortak + FFT", ORTAK + TELEFON_EK)]:
        acc, cm, model, onem = cv_degerlendir(d[cols], d["yon"], 3, yonler)
        print(f"YON  [{ad}]  dogruluk = {acc:.3f}  (sans = {d.yon.value_counts(normalize=True).max():.3f})")
        print(cm.to_string()); print("onem:", onem[onem > 0].round(3).to_dict()); print()

    # ---- yon: tur ustunden genelleme ----
    cols = ORTAK + TELEFON_EK
    for egit, test in [("alkis", "islik"), ("islik", "alkis")]:
        a, b = d[d.tur == egit], d[d.tur == test]
        m = DecisionTreeClassifier(max_depth=3, random_state=SEED).fit(a[cols], a["yon"])
        print(f"YON  {egit} ile egit -> {test} test: dogruluk = {accuracy_score(b['yon'], m.predict(b[cols])):.3f}")


if __name__ == "__main__":
    main()
