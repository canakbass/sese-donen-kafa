"""Adim 2: Arduino (iki KY-038) verisiyle yon modeli: sol / on / sag (simdilik yalniz alkis).

Telefon modeliyle AYNI kurgu: karar agaci (derinlik 3), tohum 68, 5 katli tabakali capraz
dogrulama. Karsilastirmalar:
  - tek mikrofon gibi oznitelikler (ORTAK, telefonla ayni adlar) vs iki mikrofon oznitelikleri
  - her oznitelik TEK BASINA (hangisi yonu tasiyor?)
  - telefonun yalniz alkis olaylariyla ayni test (adil karsilastirma)
  - ikinci yontem: kucuk sinir agi (MLP), ayni katlar
Cikti: defter/04_arduino_yon_cikti.txt
"""
import sys
from pathlib import Path

import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.metrics import accuracy_score, confusion_matrix
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier, export_text

sys.path.insert(0, str(Path(__file__).resolve().parent))
from arduino_olaylar import main as arduino_olaylari  # noqa: E402
from telefon_model import ORTAK, SEED  # noqa: E402

KOK = Path(__file__).resolve().parents[1]
IKI_MIK = ["fark_db", "pk_fark_db", "tepe_varis_us", "varis_us"]
YONLER = ["sol", "on", "sag"]


def cv(model, X, y):
    k = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)
    t = cross_val_predict(model, X, y, cv=k)
    cm = pd.DataFrame(confusion_matrix(y, t, labels=YONLER),
                      index=[f"gercek_{e}" for e in YONLER], columns=[f"tahmin_{e}" for e in YONLER])
    return accuracy_score(y, t), cm


def agac():
    return DecisionTreeClassifier(max_depth=3, random_state=SEED)


def main():
    d = arduino_olaylari()
    d.to_csv(KOK / "veri" / "arduino_olaylar.csv", index=False)
    d = d[d.tur == "alkis"].reset_index(drop=True)
    y = d["yon"]
    sans = y.value_counts(normalize=True).max()
    print(f"\n{len(d)} alkis olayi | yon: {y.value_counts().to_dict()} | sans (en kalabalik sinif) = {sans:.3f}")
    print(f"varis_us bos olan olay: {d.varis_us.isna().sum()} / {len(d)}, "
          f"tepe_varis_us bos: {d.tepe_varis_us.isna().sum()}\n")

    print("== KARAR AGACI (derinlik 3) ==")
    for ad, cols in [("ORTAK (tek mikrofon gibi)", ORTAK), ("IKI MIKROFON", IKI_MIK),
                     ("ORTAK + IKI MIKROFON", ORTAK + IKI_MIK)]:
        acc, cm = cv(agac(), d[cols], y)
        print(f"[{ad}]  dogruluk = {acc:.3f}")
        print(cm.to_string())
        m = agac().fit(d[cols], y)
        onem = pd.Series(m.feature_importances_, index=cols).sort_values(ascending=False)
        print("onem:", onem[onem > 0].round(3).to_dict(), "\n")

    print("== HER OZNITELIK TEK BASINA (agac, derinlik 3) ==")
    tek = {c: cv(agac(), d[[c]], y)[0] for c in ORTAK + IKI_MIK}
    for c, a in sorted(tek.items(), key=lambda x: -x[1]):
        print(f"  {c:15s} {a:.3f}")

    cols = ORTAK + IKI_MIK
    m = agac().fit(d[cols], y)
    print("\n== TUM VERIYLE EGITILMIS AGAC (Arduino'ya gomulecek aday) ==")
    print(export_text(m, feature_names=cols, decimals=1))

    print("== IKINCI YONTEM: KUCUK SINIR AGI (MLP 8 gizli noron), ayni katlar ==")
    mlp_cols = ORTAK + ["fark_db", "pk_fark_db", "tepe_varis_us"]
    for ad, c in [("ORTAK", ORTAK), ("ORTAK + IKI MIKROFON", mlp_cols)]:
        mlp = make_pipeline(SimpleImputer(strategy="median"), StandardScaler(),
                            MLPClassifier(hidden_layer_sizes=(8,), max_iter=3000, random_state=SEED))
        acc, cm = cv(mlp, d[c], y)
        print(f"[{ad}]  dogruluk = {acc:.3f}")
        print(cm.to_string(), "\n")

    print("== TELEFON, YALNIZ ALKIS OLAYLARI (ayni test, adil karsilastirma) ==")
    t = pd.read_csv(KOK / "veri" / "telefon_olaylar.csv")
    t = t[t.tur == "alkis"].reset_index(drop=True)
    acc, cm = cv(agac(), t[ORTAK], t["yon"])
    print(f"telefon alkis, ORTAK: dogruluk = {acc:.3f} ({len(t)} olay, "
          f"sans {t.yon.value_counts(normalize=True).max():.3f})")
    print(cm.to_string())


if __name__ == "__main__":
    main()
