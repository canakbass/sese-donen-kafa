"""Telefon (Phyphox 'Ses Olaylari v2') oturumlarini tek tek ses olaylarina boler.

Her oturum klasoru: veri/telefon/<no>_<yon>_<tur>/Olaylar.csv
Cikti: veri/telefon_olaylar.csv (olay basina bir satir, oznitelikler + etiketler)

Olay bulma (her oturum icin ayri):
  - taban = oturumdaki RMS'nin dB cinsinden medyani (sessizlik seviyesi)
  - bir dongu 'taban + BASLA_DB' ustune cikinca olay baslar,
    'taban + BITIR_DB' altina inene kadar surer
  - iki olay arasinda en az BOSLUK_S sessizlik olmazsa birlestirilir
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

KOK = Path(__file__).resolve().parents[1]
VERI = KOK / "veri" / "telefon"
CIKTI = KOK / "veri" / "telefon_olaylar.csv"

RATE = 48000
BASLA_DB = 15.0   # olay baslangici: tabanin 15 dB ustu
BITIR_DB = 9.0    # olay bitisi: tabanin 9 dB ustunun altina inis
BOSLUK_S = 0.25   # bundan kisa sessizlikle ayrilan parcalar tek olay sayilir


def oturum_oku(klasor: Path) -> pd.DataFrame:
    df = pd.read_csv(klasor / "Olaylar.csv")
    df.columns = ["t", "n", "rms", "tepe", "fpk", "zc"]
    df = df.dropna()
    df = df[df["n"] > 0].reset_index(drop=True)
    df["db"] = 20 * np.log10(df["rms"].clip(lower=1e-9))
    return df


def olaylari_bul(df: pd.DataFrame, basla_db: float = BASLA_DB, bitir_db: float = BITIR_DB):
    taban = float(df["db"].median())
    ust = df["db"].to_numpy() > taban + basla_db
    devam = df["db"].to_numpy() > taban + bitir_db
    t = df["t"].to_numpy()
    olaylar = []
    i = 0
    while i < len(df):
        if ust[i]:
            j = i
            while j < len(df) and devam[j]:
                j += 1
            olaylar.append([i, j])  # [i, j)
            i = j
        else:
            i += 1
    # yakin parcalari birlestir
    birlesik = []
    for a, b in olaylar:
        if birlesik and t[a] - t[birlesik[-1][1] - 1] < BOSLUK_S:
            birlesik[-1][1] = b
        else:
            birlesik.append([a, b])
    return taban, birlesik


def oznitelikler(df: pd.DataFrame, a: int, b: int, taban: float) -> dict:
    s = df.iloc[a:b]
    n = s["n"].to_numpy()
    rms = s["rms"].to_numpy()
    enerji = float(np.sum(rms**2 * n))          # sum(x^2) yaklasik
    toplam_n = float(np.sum(n))
    return {
        "t_bas": float(s["t"].iloc[0]),
        "sure_ms": toplam_n / RATE * 1000,
        "seviye_db": float(s["db"].max()) - taban,       # tabana gore en yuksek RMS
        "ort_seviye_db": 10 * np.log10(enerji / toplam_n) - taban,
        "tepe_faktor": float(s["tepe"].max() / np.sqrt(enerji / toplam_n)),
        "zcr_hz": float(s["zc"].sum() / toplam_n * RATE / 2),   # sifir gecisinden frekans
        "fft_frek_hz": float(s["fpk"].median()),               # yalniz telefonda
        "fft_frek_std": float(s["fpk"].std(ddof=0)),
        "dongu": int(b - a),
    }


def main():
    satirlar = []
    for klasor in sorted(p for p in VERI.iterdir() if p.is_dir()):
        no, yon, tur = klasor.name.split("_")
        df = oturum_oku(klasor)
        taban, olaylar = olaylari_bul(df)
        for k, (a, b) in enumerate(olaylar, 1):
            satir = {"oturum": klasor.name, "olay": k, "yon": yon, "tur": tur}
            satir.update(oznitelikler(df, a, b, taban))
            satirlar.append(satir)
        print(f"{klasor.name:12s} taban={taban:6.1f} dB  olay={len(olaylar)}")
    out = pd.DataFrame(satirlar)
    out.to_csv(CIKTI, index=False)
    print(f"\n{len(out)} olay -> {CIKTI}")
    return out


if __name__ == "__main__":
    sys.exit(main() is None)
