"""Arduino oturumlarini (veri/arduino/<no>_<yon>_<tur>/bloklar.csv) ses olaylarina boler.
Olay bulma telefonla AYNI fonksiyonla yapilir (telefon_olaylar.olaylari_bul), esikler asagida:
iki mikrofonun ortak RMS'i (karelerin ortalamasinin koku), taban = oturum medyani.

Ortak oznitelikler telefonla ayni adlari tasir (sure_ms, seviye_db, ort_seviye_db,
tepe_faktor, zcr_hz). Yalniz Arduino'da olanlar (iki mikrofon):
  fark_db     : sol - sag enerji farki (dB), olay boyunca
  pk_fark_db  : sol - sag en buyuk tepe farki (dB)
  varis_us    : ses sol mikrofona sag mikrofondan kac us ONCE geldi (sag_an - sol_an;
                analog esik ESIK_ON gecisi). Pozitif = once solda.
  tepe_varis_us: ayni isaret kurali, her kanalin en buyuk tepesinin ani ile
  d0_varis_us : ayni sey D0 (dijital cikis) kenarlariyla; kenar yoksa bos
Not: bir ornek ciftinde once sol, ~26 us sonra sag okunur; zaman damgasi cift icin tek.
Bu sabit kayma tum yonlerde aynidir (on yonundeki ortalamadan okunabilir), duzeltilmedi.
Cikti: veri/arduino_olaylar.csv
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from telefon_olaylar import olaylari_bul

KOK = Path(__file__).resolve().parents[1]
VERI = KOK / "veri" / "arduino"
CIKTI = KOK / "veri" / "arduino_olaylar.csv"
FS = 6150           # kanal basina ornek/s (kafa_kayit: blok basina ~61.5 cift, ilk okuma atilir)
BLOK_S = 0.010
GERI_BLOK = 3       # varis anini olay baslangicindan bu kadar blok once de ara
EN_FAZLA_US = 1500  # fiziksel ust sinir (~50 cm yol); asan varis farki farkli blok/yanki eslesmesi -> bos
# Esikler telefondan (15/9 dB) dusuk: KY-038 cok daha az duyarli; normal alkis 1 m'de tabanin
# ~12 dB ustunde kaldi (12 Aralik, test kayitlari). Ayni algoritma, farkli esik; raporda yazilacak.
BASLA_DB = 10.0
BITIR_DB = 4.0


def oturum_oku(yol: Path) -> pd.DataFrame:
    satirlar = [s for s in yol.read_text().splitlines() if s and not s.startswith("#")]
    df = pd.DataFrame([s.split(",") for s in satirlar]).astype(float)
    df.columns = ["t_ms", "n", "pkSol", "pkSag", "rmsSol", "rmsSag", "zcSol", "zcSag",
                  "onSol", "onSag", "tpSol", "tpSag", "dSol", "dSag", "d0Sol", "d0Sag"]
    df = df[df["n"] > 0].reset_index(drop=True)
    df["t"] = df["t_ms"] / 1000
    df["rms"] = np.sqrt((df["rmsSol"] ** 2 + df["rmsSag"] ** 2) / 2)
    df["db"] = 20 * np.log10(df["rms"].clip(lower=1e-3))
    return df


def ilk_an(s: pd.DataFrame, sutun: str) -> float:
    """Olay icinde ilk esik gecisinin mutlak ani (us); yoksa NaN."""
    v = s[s[sutun] >= 0]
    if v.empty:
        return np.nan
    return float(v["t_ms"].iloc[0] * 1000 + v[sutun].iloc[0])


def sinirla(v: float) -> float:
    return v if abs(v) <= EN_FAZLA_US else np.nan


def tepe_ani(s: pd.DataFrame, pk: str, tp: str) -> float:
    i = s[pk].idxmax()
    return float(s.at[i, "t_ms"] * 1000 + s.at[i, tp]) if s.at[i, tp] >= 0 else np.nan


def oznitelikler(df: pd.DataFrame, a: int, b: int, taban: float) -> dict:
    s = df.iloc[a:b]
    n = s["n"].to_numpy()
    e_sol = float(np.sum(s["rmsSol"] ** 2 * n))
    e_sag = float(np.sum(s["rmsSag"] ** 2 * n))
    toplam_n = float(np.sum(n))
    ort_kare = (e_sol + e_sag) / 2 / toplam_n
    genis = df.iloc[max(0, a - GERI_BLOK):b]
    return {
        "t_bas": float(s["t"].iloc[0]),
        "sure_ms": (b - a) * BLOK_S * 1000,
        "seviye_db": float(s["db"].max()) - taban,
        "ort_seviye_db": 10 * np.log10(ort_kare) - taban,
        "tepe_faktor": float(max(s["pkSol"].max(), s["pkSag"].max()) / np.sqrt(ort_kare)),
        "zcr_hz": float((s["zcSol"].sum() + s["zcSag"].sum()) / 2 / toplam_n * FS / 2),
        "fark_db": 10 * np.log10(e_sol / e_sag),
        "pk_fark_db": 20 * np.log10(s["pkSol"].max() / max(s["pkSag"].max(), 1)),
        "varis_us": sinirla(ilk_an(genis, "onSag") - ilk_an(genis, "onSol")),
        "tepe_varis_us": sinirla(tepe_ani(genis, "pkSag", "tpSag") - tepe_ani(genis, "pkSol", "tpSol")),
        "d0_varis_us": ilk_an(genis, "d0Sag") - ilk_an(genis, "d0Sol"),
        "blok": int(b - a),
    }


def main(klasorler=None):
    # yalniz numarali oturumlar (or. 1_sol_alkis); "deneme_*" klasorleri atlanir
    klasorler = klasorler or sorted(p for p in VERI.iterdir()
                                    if p.name[:1].isdigit() and (p / "bloklar.csv").exists())
    satirlar = []
    for klasor in klasorler:
        parca = klasor.name.split("_")
        yon, tur = (parca[1], parca[2]) if len(parca) >= 3 else ("?", "?")
        df = oturum_oku(klasor / "bloklar.csv")
        taban, olaylar = olaylari_bul(df, BASLA_DB, BITIR_DB)
        for k, (a, b) in enumerate(olaylar, 1):
            satir = {"oturum": klasor.name, "olay": k, "yon": yon, "tur": tur}
            satir.update(oznitelikler(df, a, b, taban))
            satirlar.append(satir)
        print(f"{klasor.name:14s} taban={taban:5.1f} dB  olay={len(olaylar)}")
    out = pd.DataFrame(satirlar)
    return out


if __name__ == "__main__":
    tek = [Path(a) if Path(a).is_dir() else VERI / a for a in sys.argv[1:]]
    out = main(tek or None)
    if not tek:
        out.to_csv(CIKTI, index=False)
        print(f"\n{len(out)} olay -> {CIKTI}")
    else:
        pd.set_option("display.width", 200)
        print(out.drop(columns=["oturum"]).round(1).to_string(index=False))
