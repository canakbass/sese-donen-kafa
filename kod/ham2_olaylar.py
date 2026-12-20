"""HAM iki kanal oturumlarini (veri/arduino_ham/<ad>/ham.npy) olaylara boler ve oznitelik cikarir.

Olay bulma: 64 ciftlik cerceveler (~10.4 ms) uzerinden ortak RMS dB, telefonla ayni fonksiyon
(telefon_olaylar.olaylari_bul), Arduino esikleri (10 / 4 dB).
Oznitelikler: telefonla ortak olanlar (sure_ms, seviye_db, ort_seviye_db, tepe_faktor, zcr_hz) ve
  fark_db  : ilk ~20 ms'de sol - sag enerji farki (dB)
  varis_us : ses SAG mikrofona SOL'dan kac us SONRA geldi (pozitif = once solda).
             Capraz ilinti: olay basindan -1.3 ms .. +8 ms penceresi, 16 kat FFT aradegerleme.
             Bir ciftte once sol, yarim cift sonra sag okunur -> + cift_us/2 duzeltmesi.
  ilinti   : capraz ilinti tepe degeri (0-1; varis olcumunun guvenilirligi)
Kullanim: python kod/ham2_olaylar.py [oturum ...]    (oturum verilmezse numarali hepsi -> CSV)
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from telefon_olaylar import olaylari_bul  # noqa: E402

KOK = Path(__file__).resolve().parents[1]
VERI = KOK / "veri" / "arduino_ham"
CIKTI = KOK / "veri" / "arduino_ham_olaylar.csv"
CIFT = 64
BASLA_DB, BITIR_DB = 10.0, 4.0
ONCE, SONRA = 8, 48          # varis penceresi (ornek): baslangictan once / sonra
EN_LAG = 8                   # +-8 ornek (~1.3 ms) ara
UST = 16                     # aradegerleme kati


def oku(klasor: Path):
    x = np.load(klasor / "ham.npy").astype(float)
    meta = dict(s.split("=", 1) for s in (klasor / "meta.txt").read_text().split("\n") if "=" in s)
    return x, float(meta["cift_us"])


def cerceve_ozet(x: np.ndarray, cift_us: float) -> tuple[pd.DataFrame, np.ndarray]:
    """kafa_kayit ile ayni: cerceve basina dc'ye gore tepe/rms; dc yavas izlenir."""
    n = len(x) // CIFT
    f = x[:n * CIFT].reshape(n, CIFT, 2)
    dc = np.empty((n, 2))
    d = f[0].mean(0)
    for i in range(n):
        dc[i] = d
        d = d + (f[i].mean(0) - d) / 16
    y = f - dc[:, None, :]
    rms = np.sqrt((y ** 2).mean(1))
    pk = np.abs(y).max(1)
    zc = (np.diff(np.sign(y), axis=1) != 0).sum(1)
    df = pd.DataFrame({"t": np.arange(n) * CIFT * cift_us / 1e6,
                       "rmsSol": rms[:, 0], "rmsSag": rms[:, 1], "pkSol": pk[:, 0], "pkSag": pk[:, 1],
                       "zcSol": zc[:, 0], "zcSag": zc[:, 1]})
    df["rms"] = np.sqrt((df.rmsSol ** 2 + df.rmsSag ** 2) / 2)
    df["db"] = 20 * np.log10(df["rms"].clip(lower=1e-3))
    return df, y.reshape(-1, 2)


def varis(y: np.ndarray, a: int, b: int, cift_us: float):
    """Olay [a,b) cercevelerinde: baslangic ani, sonra capraz ilinti ile sol-sag gecikmesi."""
    s0, s1 = max(0, (a - 2) * CIFT), b * CIFT
    seg = np.abs(y[s0:s1]).max(1)
    n0 = s0 + int(np.argmax(seg >= 0.3 * seg.max()))         # tepenin %30'unu ilk gecen ornek
    w0, w1 = max(0, n0 - ONCE), min(len(y), n0 + SONRA)
    p = y[w0:w1] - y[w0:w1].mean(0)
    p = p * np.hanning(len(p))[:, None]
    m = len(p) * UST
    u = np.fft.irfft(np.fft.rfft(p, axis=0), n=m, axis=0) * UST  # 16 kat aradegerleme
    l, r = u[:, 0], u[:, 1]
    lagler = np.arange(-EN_LAG * UST, EN_LAG * UST + 1)
    c = np.array([np.dot(l[max(0, -k):m - max(0, k)], r[max(0, k):m - max(0, -k)]) for k in lagler])
    c = c / (np.sqrt(np.dot(l, l) * np.dot(r, r)) + 1e-12)
    k = lagler[int(np.argmax(c))]
    return k / UST * cift_us + cift_us / 2, float(c.max()), n0


def oznitelikler(df, y, a, b, taban, cift_us):
    s = df.iloc[a:b]
    e0 = float((s.rmsSol ** 2).sum()); e1 = float((s.rmsSag ** 2).sum())
    ilk = df.iloc[a:min(b, a + 2)]
    i0 = float((ilk.rmsSol ** 2).sum()); i1 = float((ilk.rmsSag ** 2).sum())
    ort_kare = (e0 + e1) / 2 / len(s)
    v, kor, _ = varis(y, a, b, cift_us)
    fs = 1e6 / cift_us
    return {
        "t_bas": float(s.t.iloc[0]),
        "sure_ms": (b - a) * CIFT * cift_us / 1000,
        "seviye_db": float(s.db.max()) - taban,
        "ort_seviye_db": 10 * np.log10(ort_kare) - taban,
        "tepe_faktor": float(max(s.pkSol.max(), s.pkSag.max()) / np.sqrt(ort_kare)),
        "zcr_hz": float((s.zcSol.sum() + s.zcSag.sum()) / 2 / (len(s) * CIFT) * fs / 2),
        "fark_db": 10 * np.log10((i0 + 1e-9) / (i1 + 1e-9)),
        "varis_us": v,
        "ilinti": kor,
    }


def main(adlar=None):
    klasorler = ([VERI / a for a in adlar] if adlar else
                 sorted(p for p in VERI.iterdir() if p.name[:1].isdigit() and (p / "ham.npy").exists()))
    satirlar = []
    for k in klasorler:
        parca = k.name.split("_")
        yon, tur = (parca[1], parca[2]) if len(parca) >= 3 and parca[0].isdigit() else ("?", "?")
        x, cift_us = oku(k)
        df, y = cerceve_ozet(x, cift_us)
        taban, olaylar = olaylari_bul(df, BASLA_DB, BITIR_DB)
        for i, (a, b) in enumerate(olaylar, 1):
            r = {"oturum": k.name, "olay": i, "yon": yon, "tur": tur}
            r.update(oznitelikler(df, y, a, b, taban, cift_us))
            satirlar.append(r)
        print(f"{k.name:16s} cift {cift_us:.1f} us  taban={taban:5.1f} dB  olay={len(olaylar)}")
    return pd.DataFrame(satirlar)


if __name__ == "__main__":
    adlar = sys.argv[1:]
    out = main(adlar or None)
    if adlar:
        pd.set_option("display.width", 200)
        print(out.drop(columns=["oturum", "yon", "tur"]).round(2).to_string(index=False))
    else:
        out.to_csv(CIKTI, index=False)
        print(f"\n{len(out)} olay -> {CIKTI}")
