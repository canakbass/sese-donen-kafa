"""Kaggle defterini (defter/sese_donen_kafa.ipynb) uretir. Hucreler asagida sirayla.

Defter butun sayilari Kaggle veri setinden kendisi hesaplar; metindeki yorumlar o sayilara dayanir.
Yerelde denemek: .venv/bin/python kod/defter_olustur.py --dene
"""
import json
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
HUCRELER = []


def md(s):
    HUCRELER.append(("markdown", s.strip("\n")))


def kod(s):
    HUCRELER.append(("code", s.strip("\n")))


once = (KOK / "defter" / "01_once_tahmin.md").read_text().strip()
once = once.replace("## 1. Önce tahmin (eğitimden ÖNCE)\n", "").strip()

# ---------------------------------------------------------------- baslik
md("""
# Proje 10 - Sese dönen kafa
Grup: Hayrettin Can Akbaş         Veri seti: https://www.kaggle.com/datasets/canakbasss/sese-donen-kafa

İki KY-038 ses modülü sesin soldan, önden ya da sağdan geldiğini ve alkış mı ıslık mı olduğunu buluyor.
Model Arduino Uno'nun içinde çalışıyor: servo kafayı sesin yönüne çeviriyor, ıslıkta LED ayrıca yanıp sönüyor.
Bilgisayar yalnız veri toplarken ve test sonuçlarını yazarken bağlı.
""")

kod(r"""
import glob, os, re, warnings
import numpy as np, pandas as pd, matplotlib.pyplot as plt
from IPython.display import Image, Markdown, display
from sklearn.exceptions import ConvergenceWarning
from sklearn.metrics import accuracy_score, confusion_matrix
from sklearn.model_selection import (GridSearchCV, GroupKFold, LeaveOneGroupOut,
                                     StratifiedKFold, cross_val_predict)
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier, export_text
warnings.filterwarnings("ignore", category=ConvergenceWarning)
pd.set_option("display.precision", 3)

bul = glob.glob("/kaggle/input/**/arduino_olaylar.csv", recursive=True) or glob.glob("../kaggle/arduino_olaylar.csv")
VERI = os.path.dirname(bul[0])
SEED = 68                                   # ogrenci no son iki hane
YONLER, TURLER = ["sol", "on", "sag"], ["alkis", "islik"]
BICIM = ["sure_ms", "seviye_db", "ort_seviye_db", "tepe_faktor", "zcr_hz"]
SIDDET = ["ilk_fark_db", "fark_db", "tepe_fark_db"]
ZAMAN = ["gecikme_us", "ilinti_egim", "ilinti"]
OZELLIK = BICIM + SIDDET + ZAMAN            # kartin hesapladigi sira (ozellik.h)

ard = pd.read_csv(f"{VERI}/arduino_olaylar.csv")
pen = pd.read_csv(f"{VERI}/arduino_pencereler.csv")
saha = pd.read_csv(sorted(glob.glob(f"{VERI}/saha_*.csv"))[0])
parite = pd.read_csv(f"{VERI}/parite_10_ornek.csv")

def matris(y, t, adlar):
    return pd.DataFrame(confusion_matrix(y, t, labels=adlar), index=[f"gerçek {a}" for a in adlar], columns=adlar)

def matris_ciz(ax, y, t, adlar, baslik):
    m = confusion_matrix(y, t, labels=adlar)
    ax.imshow(m, cmap="Blues")
    for i in range(len(adlar)):
        for j in range(len(adlar)):
            ax.text(j, i, m[i, j], ha="center", va="center", color="white" if m[i, j] > m.max() / 2 else "black")
    ax.set_xticks(range(len(adlar)), adlar); ax.set_yticks(range(len(adlar)), adlar)
    ax.set_xlabel("tahmin"); ax.set_ylabel("gerçek"); ax.set_title(baslik, fontsize=10)

def foto(ad, aciklama, genislik=520):
    yol = glob.glob(f"{VERI}/{ad}")
    if yol:
        display(Image(filename=yol[0], width=genislik))
    else:
        display(Markdown(f"*({aciklama}: fotoğraf veri setine eklenecek)*"))
print("veri:", VERI, "| Arduino:", len(ard), "ses | saha:", len(saha), "deneme")
""")

# ---------------------------------------------------------------- 0
md("""
## 0. Özet tablosu

| Telefon modeli doğruluğu | Telefon modeli -> Arduino verisi |
|---|---|
| tür %100, yön %39 (şans %33) | tür %92, yön %33 |
| **En iyi Arduino modeli** | **Gömülü model saha testi (24 deneme)** |
| yön: MLP %84, tür: karar ağacı %99 (görülmemiş turda) | yön %75, tür %88 |

Bu sayıları aşağıdaki hücreler veriden hesaplıyor; defterin son hücresi aynı tabloyu koddan yeniden üretiyor.
""")

# ---------------------------------------------------------------- 1
md("## 1. Önce tahmin (eğitimden ÖNCE, tarihli)\n\nAşağıdaki tahminleri her modeli eğitmeden önce yazdım; sonradan değiştirmedim.\n\n" + once)

# ---------------------------------------------------------------- 2
md("""
## 2. Düzenek: fotoğraflar, bağlantı şeması, sınıflar, kayıt protokolü

**Malzemeler:** Arduino Uno, 2 × KY-038 ses modülü, MG90S servo (kafayı çevirir), LED + 220 Ω direnç.
Telefon tarafında Phyphox. Mikrofonlar servonun üstündeki köpük kafanın iki yanında, yanlara bakıyor; aralarındaki
uzaklık 4 cm (cetvelle ölçüldü) ve arada köpük bir blok var.

| Parça | Ucu | Arduino |
|---|---|---|
| Sol mikrofon (KY-038) | A0 (analog çıkış) | A1 |
| Sağ mikrofon (KY-038) | A0 (analog çıkış) | A0 |
| Servo | sinyal | D10 |
| Servo | + / − | 4 × AA pil (6 V) / GND, toprak Arduino ile ortak |
| LED (+220 Ω) | anot | D6 |
| Mikrofonlar | + / − | 5V / GND |

Arduino USB'den (bilgisayar) besleniyor. Servo ayrı pilden besleniyor; böylece motor dönerken çektiği akım
mikrofonların beslemesini oynatmıyor.

Mikrofonların dijital ucu (D0) kullanılmadı: yalnız "eşik geçildi mi" bilgisini veriyor, ses gücünü ve biçimini vermiyor.

**Sınıflar:** yön (sol / ön / sağ) ve tür (alkış / ıslık). İki ayrı model: yön modeli 3 sınıf, tür modeli 2 sınıf.

**Kayıt protokolü (Arduino):**
- Kart iki kanalı 100 µs'de bir okur (kanal başına 10 kHz), 10 ms'lik bloklarla sessizliği izler.
- Ses başlayınca 19,2 ms'lik bir ham pencere ayırır, ses bitene (250 ms sessizlik) kadar biriktirir.
- Öznitelikleri kartın kendisi hesaplar; veri toplamada da canlı kararda da aynı kod çalışır (`ozellik.h`).
- 5 tur × 3 yön × (5 alkış + 5 ıslık) = 150 ses. Her turda yönlerin sırası karışık, böylece kayıt sırası yön bilgisi taşımaz.
- 1., 3. ve 5. tur 100 cm, 2. ve 4. tur 50 cm: model tek bir uzaklığa alışmasın diye.
- Kayıttan önce iki mikrofonun potu, sessizlikte A0 voltajı yaklaşık 1,5 V olacak şekilde ayarlandı
  (`mikrofon_ayari.csv`). İki mikrofon eşit değil; model aradaki sabit farkı kendisi öğrenir.
""")
kod(r"""
foto("foto_kurulum*", "Kurulumun tamamı")
foto("foto_kafa*", "Kafa: iki mikrofon, servo, LED")
foto("foto_mikrofon*", "Mikrofon aralığı")
""")

# ---------------------------------------------------------------- 3
md("""
## 3. Telefonla keşif ve ilk model

Telefonla (Phyphox, kendi hazırladığım "Ses Olayları" deneyi, yaklaşık 30 ms'lik dilimler) her yön × tür için ayrı
bir oturum kaydettim. Bir oturumdaki dilimleri ses olaylarına ayırıyorum: oturumun ortanca seviyesi sessizlik kabul
ediliyor; seviye bunun 15 dB üstüne çıkınca olay başlıyor, 9 dB üstünün altına inince bitiyor; 0,25 s'den kısa
aralar birleştiriliyor.
""")
kod(r"""
RATE = 48000
def oturum_oku(yol):
    df = pd.read_csv(yol); df.columns = ["t", "n", "rms", "tepe", "fpk", "zc"]
    df = df.dropna(); df = df[df["n"] > 0].reset_index(drop=True)
    df["db"] = 20 * np.log10(df["rms"].clip(lower=1e-9)); return df

def olaylari_bul(df, basla_db=15.0, bitir_db=9.0, bosluk_s=0.25):
    taban = float(df["db"].median()); db = df["db"].to_numpy(); t = df["t"].to_numpy()
    olaylar, i = [], 0
    while i < len(df):
        if db[i] > taban + basla_db:
            j = i
            while j < len(df) and db[j] > taban + bitir_db: j += 1
            olaylar.append([i, j]); i = j
        else: i += 1
    birlesik = []
    for a, b in olaylar:
        if birlesik and t[a] - t[birlesik[-1][1] - 1] < bosluk_s: birlesik[-1][1] = b
        else: birlesik.append([a, b])
    return taban, birlesik

def oznitelik(df, a, b, taban):
    s = df.iloc[a:b]; n = s["n"].to_numpy(); rms = s["rms"].to_numpy()
    enerji = float(np.sum(rms**2 * n)); N = float(np.sum(n))
    return {"sure_ms": N / RATE * 1000, "seviye_db": float(s["db"].max()) - taban,
            "ort_seviye_db": 10 * np.log10(enerji / N) - taban, "tepe_faktor": float(s["tepe"].max() / np.sqrt(enerji / N)),
            "zcr_hz": float(s["zc"].sum() / N * RATE / 2), "fft_frek_hz": float(s["fpk"].median())}

satir = []
for yol in sorted(glob.glob(f"{VERI}/telefon_[0-9]_*.csv")):
    _, no, yon, tur = os.path.basename(yol)[:-4].split("_")
    df = oturum_oku(yol); taban, olaylar = olaylari_bul(df)
    for a, b in olaylar: satir.append({"oturum": f"{no}_{yon}_{tur}", "yon": yon, "tur": tur, **oznitelik(df, a, b, taban)})
tel = pd.DataFrame(satir)
print(len(tel), "telefon olayı"); display(tel.groupby(["yon", "tur"]).size().unstack())
""")
kod(r"""
cv5 = StratifiedKFold(5, shuffle=True, random_state=SEED)
TEL = {}
fig, eks = plt.subplots(1, 2, figsize=(8, 3.4))
for ax, (hedef, adlar) in zip(eks, [("tur", TURLER), ("yon", YONLER)]):
    m = DecisionTreeClassifier(max_depth=3, random_state=SEED)
    t = cross_val_predict(m, tel[BICIM], tel[hedef], cv=cv5)
    TEL[hedef] = accuracy_score(tel[hedef], t)
    matris_ciz(ax, tel[hedef], t, adlar, f"Telefon {hedef}: %{100 * TEL[hedef]:.1f}")
plt.tight_layout(); plt.show()
m = DecisionTreeClassifier(max_depth=3, random_state=SEED).fit(tel[BICIM], tel["tur"])
print(export_text(m, feature_names=BICIM, decimals=1))
""")
md("""
Telefonla alkış/ıslık ayrımı kolay, yön ise şans düzeyinde (%33). Bu beklenen sonuç: tek mikrofonda sesin
nereden geldiğini söyleyen bir ipucu yok. Yön için ikinci bir mikrofon gerekiyor; Arduino tarafının asıl nedeni bu.
""")

# ---------------------------------------------------------------- 4
md("""
## 4. Arduino verisi ve telefon modelinin düşüşü

150 ses; her yön 50, her tür 75 kayıt (yönerge sınıf başına en az 40 istiyor). Hiçbir ses ölçüm sınırına
çarpmadı (`kirpilan`) ve hiçbiri 2 saniyelik üst sınıra takılmadı (`uzun`).
""")
kod(r"""
display(pd.crosstab([ard.yon], [ard.tur, ard.mesafe_cm]))
print("tavana vuran ses:", int((ard.kirpilan > 2).sum()), "| 2 s'ye takılan:", int(ard.uzun.sum()))
display(ard.groupby(["tur"])[BICIM].median())
""")
md("Örnek ham pencereler: sol ve sağ mikrofon, 19,2 ms (ses başlamadan 3,2 ms önceden itibaren).")
kod(r"""
fig, eks = plt.subplots(2, 3, figsize=(11, 4.6), sharex=True)
tz = (np.arange(192) - 32) * 0.1
for r, tur in enumerate(TURLER):
    for c, yon in enumerate(YONLER):
        i = ard[(ard.tur == tur) & (ard.yon == yon) & (ard.tur_no == 3)].id.iloc[0]
        p = pen[pen.id == i].iloc[0]
        eks[r, c].plot(tz, p.filter(like="sol_").to_numpy(), lw=.8, label="sol (A1)")
        eks[r, c].plot(tz, p.filter(like="sag_").to_numpy(), lw=.8, label="sağ (A0)")
        eks[r, c].set_title(f"{yon} {tur} (ses {i})", fontsize=9)
eks[0, 0].legend(fontsize=8); eks[1, 1].set_xlabel("ms"); eks[0, 0].set_ylabel("ADC adımı")
plt.tight_layout(); plt.show()
""")
md("""
**Telefon modeli Arduino verisinde:** telefonda eğitilen ağaç (aynı beş ses biçimi özniteliği) Arduino'nun 150 sesinde
deneniyor. Aynı olay, farklı cihaz.
""")
kod(r"""
DUSUS = {}
for hedef in ["tur", "yon"]:
    m = DecisionTreeClassifier(max_depth=3, random_state=SEED).fit(tel[BICIM], tel[hedef])
    DUSUS[hedef] = accuracy_score(ard[hedef], m.predict(ard[BICIM]))
    print(f"{hedef}: telefonda (5 katlı) %{100 * TEL[hedef]:.1f}  ->  Arduino verisinde %{100 * DUSUS[hedef]:.1f}")
m = DecisionTreeClassifier(max_depth=3, random_state=SEED).fit(tel[BICIM], tel["tur"])
display(matris(ard["tur"], m.predict(ard[BICIM]), TURLER))
display(pd.DataFrame({"telefon": tel.groupby("tur")[BICIM].median().stack(),
                      "Arduino": ard.groupby("tur")[BICIM].median().stack()}).unstack(0).round(1))
""")
md("""
Tür doğruluğu telefondan Arduino'ya düşüyor. Ağacın eşikleri telefonun ölçeğinde: telefon olayı 30 ms'lik
dilimlerle ölçüyor ve uzun yankıyı da olaya katıyor; Arduino 10 ms'lik bloklarla ve 10 kHz örneklemeyle ölçüyor.
Aynı alkışın süresi, tepe faktörü ve sıfır geçişi iki cihazda farklı sayılar veriyor (tablo). Yön zaten telefonda
öğrenilemediği için Arduino'da da şans düzeyinde kalıyor.
""")

# ---------------------------------------------------------------- 5
md("""
## 5. Öznitelikler, iki yöntem, karışıklık matrisleri

**Öznitelikler (11 tane, hepsini kart hesaplıyor):**

| Grup | Öznitelik | Neden |
|---|---|---|
| Ses biçimi | `sure_ms`, `seviye_db`, `ort_seviye_db`, `tepe_faktor`, `zcr_hz` | Telefonla aynı tanımlar; alkış kısa ve sivri, ıslık uzun ve düz |
| Şiddet farkı | `ilk_fark_db` (ilk 2,5 ms), `fark_db` (pencere), `tepe_fark_db` | Ses hangi mikrofona daha güçlü geliyor |
| Zaman farkı | `gecikme_us`, `ilinti_egim`, `ilinti` | İki kanalın kaydırmalı benzerliği: ses hangi mikrofona önce geliyor |

Yön için şiddet mi zaman mı daha iyi, bunu ben seçmedim: hepsi iki modele de verildi.

**İki yöntem:**
- **Karar ağacı:** derinlik {2, 3, 4, 5, 6} (yönerge Uno için ≤ 6 diyor), yapraktaki en az örnek {2, 5}.
- **Küçük sinir ağı (MLP):** 11 → 8 (ReLU) → çıkış. 8 nöron Uno'nun belleğine rahat sığıyor (yaklaşık 120 ağırlık).
  Düzenleme gücü alpha {0,1; 1; 10}: 150 örnekte ezberlemeyi önlemek için. Girdiler μ/σ ile ölçekleniyor.

**Doğrulama:** Aynı turdaki sesler birbirine benzer (aynı an, aynı duruş). Bu yüzden her seferinde bir tur
tamamen dışarıda bırakılıyor (5 katlı, turlara göre). Hiperparametre yalnız kalan 4 turda seçiliyor (iç içe
doğrulama); dışarıdaki tur hiç görülmüyor. Seçim kuralı baştan konuldu: MLP ağaçtan en az 3 puan iyi değilse daha
basit olan ağaç gömülür.
""")
kod(r"""
def adaylar():
    return {"agac": (DecisionTreeClassifier(random_state=SEED), {"max_depth": [2, 3, 4, 5, 6], "min_samples_leaf": [2, 5]}),
            "sinir_agi": (make_pipeline(StandardScaler(), MLPClassifier((8,), activation="relu", solver="lbfgs",
                                                                        max_iter=800, random_state=SEED)),
                          {"mlpclassifier__alpha": [0.1, 1.0, 10.0]})}

def ara(ad, n_grup):
    m, izgara = adaylar()[ad]
    return GridSearchCV(m, izgara, cv=GroupKFold(min(4, n_grup)))

def disarida_tur(ad, X, y, g):
    t = np.empty(len(y), dtype=object)
    for a, b in LeaveOneGroupOut().split(X, y, g):
        t[b] = ara(ad, len(set(g[a]))).fit(X.iloc[a], y[a], groups=g[a]).predict(X.iloc[b])
    return t

X = ard[OZELLIK].astype("float32"); g = ard["tur_no"].to_numpy()
SONUC, TAHMIN, SECIM, MODEL = {}, {}, {}, {}
for hedef, adlar in [("yon", YONLER), ("tur", TURLER)]:
    y = ard[hedef].to_numpy()
    fig, eks = plt.subplots(1, 2, figsize=(8, 3.4))
    for ax, ad in zip(eks, adaylar()):
        t = disarida_tur(ad, X, y, g); TAHMIN[(hedef, ad)] = t
        SONUC[(hedef, ad)] = accuracy_score(y, t)
        matris_ciz(ax, y, t, adlar, f"{hedef} - {ad}: %{100 * SONUC[(hedef, ad)]:.1f}")
    plt.tight_layout(); plt.show()
    SECIM[hedef] = "sinir_agi" if SONUC[(hedef, "sinir_agi")] >= SONUC[(hedef, "agac")] + 0.03 else "agac"
    MODEL[hedef] = ara(SECIM[hedef], 5).fit(X, y, groups=g)
    print(f"{hedef}: seçilen {SECIM[hedef]}, ayar {MODEL[hedef].best_params_} (şans %{100 * pd.Series(y).value_counts(normalize=True).max():.0f})")
display(pd.Series({f"{h} / {a}": f"%{100 * v:.1f}" for (h, a), v in SONUC.items()}, name="görülmemiş turda doğruluk").to_frame())
""")
kod(r"""
# Uzaklığa gore: secilen yontemin gorulmemis turdaki dogrulugu
display(pd.DataFrame({h: pd.Series(TAHMIN[(h, SECIM[h])] == ard[h].to_numpy()).groupby(ard.mesafe_cm).mean().map(lambda v: f"%{100 * v:.0f}")
                      for h in ["yon", "tur"]}).rename_axis("uzaklık (cm)"))
print(export_text(MODEL["tur"].best_estimator_, feature_names=OZELLIK, decimals=2))
""")
md("""
**Yorum:**
- **Yön:** MLP ağaçtan daha iyi ve fark 3 puandan büyük, bu yüzden yön için MLP gömüldü. En çok karışan sınıflar
  matriste görülüyor; hatalar çoğunlukla ön ile yanlar arasında. Ön, iki yanın arasında olduğu için bu beklenen bir durum.
- **Tür:** Ağaç tek bir öznitelikle (`tepe_faktor`) neredeyse hatasız ayırıyor. MLP daha iyi değil, bu yüzden ağaç gömüldü.
""")

# ---------------------------------------------------------------- 6
md("""
## 6. Sensör çıkarma deneyi

Her öznitelik grubu sırayla çıkarılıyor (ya da yalnız o bırakılıyor) ve model aynı doğrulamayla yeniden eğitiliyor.
**Bir mikrofonu çıkarmak**, şiddet ve zaman farkının ikisini birden kaybetmek demek: geriye yalnız ses biçimi kalır.
""")
kod(r"""
GRUP = {"şiddet farkı": SIDDET, "zaman farkı": ZAMAN, "ses biçimi": BICIM}
cikar = []
for hedef in ["yon", "tur"]:
    y = ard[hedef].to_numpy(); ad = SECIM[hedef]
    satir = {"hedef": hedef, "yöntem": ad, "hepsi": SONUC[(hedef, ad)]}
    for gad, s in GRUP.items():
        satir[f"yalnız {gad}"] = accuracy_score(y, disarida_tur(ad, X[s], y, g))
        satir[f"{gad} çıkınca"] = accuracy_score(y, disarida_tur(ad, X.drop(columns=s), y, g))
    satir["bir mikrofon çıkınca"] = satir["yalnız ses biçimi"]
    cikar.append(satir)
cikar = pd.DataFrame(cikar).set_index("hedef")
display(cikar.map(lambda v: f"%{100 * v:.1f}" if isinstance(v, float) else v).T)
display(ard.groupby("yon")[["gecikme_us", "ilinti_egim", "fark_db", "ilk_fark_db"]].median())
""")
md("""
**Fiziksel neden:**
- **Yön için en önemli grup zaman farkı.** Çıkarılınca doğruluk en çok o zaman düşüyor; tek başına bırakılınca da
  hepsine yakın kalıyor. Ses, geldiği taraftaki mikrofona birkaç on mikrosaniye önce ulaşıyor ve iki kanalın
  kaydırmalı benzerliği bunu yakalıyor.
- **Dikkat:** 4 cm arayla gerçek varış farkı en fazla yaklaşık 117 µs olabilir (0,04 m / 343 m/s). Ölçülen
  `gecikme_us` ise sağdan gelen seslerde -300 µs civarında. Yani bu sayı saf varış süresi değil: iki modülün farklı
  kazancı ve oda yankısı ilintinin tepesini kaydırıyor. Yine de her yön için tutarlı olduğundan model onu bir ipucu
  olarak kullanabiliyor.
- **Şiddet farkı tek başına zayıf.** Mikrofonlar yanlara bakıyor ve aralarında köpük bir blok var; yine de 4 cm'lik
  küçük bir kafada ses köpüğün etrafından dolaşıyor, iki mikrofona gelen güç çok az farklı oluyor. Tablo bunu
  gösteriyor: soldan gelen seste sol mikrofon ~5 dB önde, ama ön ve sağ arasında fark neredeyse yok. Üstelik iki
  modülün hassasiyeti farklı, bu da gerçek farkın üstüne sabit bir fark ekliyor.
- **Bir mikrofon çıkınca** yön %43'e iniyor (şans %33): telefonla gördüğümüz durumun benzeri. Kalan küçük fark
  büyük ihtimalle kayıt koşullarından (her yönün ses seviyesi biraz farklı).
- **Tür için ses biçimi yeterli.** Alkış ani bir patlama (tepesi ortalamasının çok üstünde), ıslık düz bir ton.
  Ses biçimi çıkarılınca tür doğruluğu belirgin biçimde düşüyor.
""")

# ---------------------------------------------------------------- 7
md("""
## 7. Gömme: Python ile Arduino aynı kararı veriyor mu? (10 örnek)

`kod/egit.py` seçilen modelleri C koduna çevirdi (`model.h`). Tür ağacı iç içe `if` olarak, yön MLP'si ağırlık
dizileri + iki döngü olarak yazıldı; μ ve σ da sabit olarak kodda. Modelle birlikte program 15,9 KB (Uno'nun %49'u),
bellek 1069 bayt (%52). Ağırlıklar program belleğinde (PROGMEM) durduğu için RAM'e yük olmuyor.

Test: her yön × tür birleşiminden örnekler seçildi. Öznitelikler seri porttan karta gönderildi (`X` komutu),
kart kendi modeliyle karar verdi ve aynı örnekte Python'un kararı yanına yazıldı.
""")
kod(r"""
display(parite)
print("aynı karar:", int(parite.ayni.sum()), "/", len(parite))
""")
md("Ek kontrol: `model.h`'deki sayılarla yazılan ileri yayılım, defterdeki modelle 150 sesin hepsinde aynı kararı veriyor mu?")
kod(r"""
h = open(f"{VERI}/model.h").read()
def dizi(ad): return np.array([float(v.rstrip("f")) for v in re.search(ad + r"\[\] PROGMEM = \{([^}]*)\}", h).group(1).split(",")])
ORT, SAP, W1, B1, W2, B2 = (dizi("yon_" + k) for k in ("ORT", "SAPMA", "W1", "B1", "W2", "B2"))
W1, W2 = W1.reshape(-1, 11), W2.reshape(3, -1)
siniflar = np.array(sorted(YONLER))                   # sklearn sirasi: on, sag, sol
def kart_yon(x):
    a = np.maximum(W1 @ ((x - ORT) / SAP) + B1, 0); return siniflar[np.argmax(W2 @ a + B2)]
esik = [float(v.rstrip("f")) for v in re.findall(r"f\[3\] <= ([0-9.e+-]+f)", h)]
def kart_tur(x): return "islik" if x[3] <= esik[0] else "alkis"
k_yon = np.array([kart_yon(x) for x in X.to_numpy(np.float32)]); k_tur = np.array([kart_tur(x) for x in X.to_numpy(np.float32)])
print("yön : model.h ile defterdeki model aynı:", int((k_yon == MODEL["yon"].predict(X)).sum()), "/", len(X))
print("tür : model.h ile defterdeki model aynı:", int((k_tur == MODEL["tur"].predict(X)).sum()), "/", len(X))
""")
md("""
Not: Karttaki model yerelde eğitildi; bu defter aynı veriyle, aynı tohumla yeniden eğitiyor. Sayılar birebir tutmazsa
nedeni kütüphane sürümü farkıdır; karttaki karar `model.h`'deki sayılarla verilir.
""")

# ---------------------------------------------------------------- 8
md("""
## 8. Elle tek tahmin (el yazısı sayfa fotoğrafı)

Okuma: saha testinin 17. denemesi, önden alkış. Kart seri porttan "ön, alkış" yazdı. Kâğıtta:
1. 11 öznitelik μ/σ ile ölçeklendi.
2. Gizli katmanın 0. ve 3. nöronu hesaplandı: z = Σ w·s + b, a = max(0, z). 0. nöron pozitif çıktı, 3. nöronu ReLU sıfırladı.
3. Çıkış puanları karşılaştırıldı, en büyüğü "ön" oldu.
4. Tür ağacında iki düğümden geçildi: tepe_faktor 19,04 > 3,89 ve > 4,28 → alkış.
""")
kod(r"""
foto("foto_elle_tahmin*", "El yazısı sayfa", genislik=900)
x = saha[saha.deneme == 17][OZELLIK].astype(float).to_numpy()[0]
s = (x - ORT) / SAP; z = W1 @ s + B1
print("ölçekli girdi s:", np.round(s, 3))
print("0. nöron z =", round(z[0], 3), "a =", round(max(z[0], 0), 3), "| 3. nöron z =", round(z[3], 3), "a =", round(max(z[3], 0), 3))
c = W2 @ np.maximum(z, 0) + B2
print("çıkış puanları:", dict(zip(siniflar, np.round(c, 3))), "-> karar:", kart_yon(x), "| tür:", kart_tur(x))
""")

# ---------------------------------------------------------------- 9
md("""
## 9. Saha testi ve kontrol döngüsü

Model karttayken bilgisayar karar vermiyor. Döngü: **mikrofonlar ölçer → kart öznitelikleri hesaplar → model karar
verir → servo kafayı sesin yönüne çevirir (ıslıkta LED de yanıp söner) → 1,5 s bakar, ortaya döner → sessizliği
yeniden ölçüp dinlemeye devam eder.** Servo dönerken kart dinlemez; kendi motor sesini duymasın diye.

24 yeni deneme (6 birleşim × 4, sıra rastgele). Bilgisayar yalnız sıradaki denemeyi ekrana yazdı ve kartın kararını
kaydetti. Duyulmayan ses yanlış sayıldı. İlk denemelerde yöntemi tam oturtamadım (1. ve 6. denemede kart sesi
algılamadı); bu denemeler çıkarılmadan raporlanıyor. Uzaklık bu testte sabit tutulmadı.
""")
kod(r"""
yd = (saha.yon == saha.yon_tahmin).mean(); td = (saha.tur == saha.tur_tahmin).mean()
iki = ((saha.yon == saha.yon_tahmin) & (saha.tur == saha.tur_tahmin)).mean()
print(f"{len(saha)} deneme | yön %{100 * yd:.0f} ({int(yd * len(saha))}/{len(saha)}) | tür %{100 * td:.0f} ({int(td * len(saha))}/{len(saha)}) | ikisi birden %{100 * iki:.0f}")
display(pd.crosstab(saha.yon, saha.yon_tahmin, rownames=["gerçek yön"], colnames=["kartın kararı"]))
display(pd.crosstab(saha.tur, saha.tur_tahmin, rownames=["gerçek tür"], colnames=["kartın kararı"]))
display(saha[["deneme", "yon", "tur", "yon_tahmin", "tur_tahmin", "seviye_db"]])
""")
md("""
Sahada yön doğruluğu çapraz doğrulamadakinin altında. 24 denemenin 2'sinde kart sesi hiç algılamadı (ilk
denemeler). Yanlış yön kararlarının çoğunda ön yön var (ön sesin yana, yan sesin öne kayması); bu da çapraz
doğrulamadaki karışıklıkla aynı yönde. Saha testi tek seferlik ve 24 deneme az: bir denemenin değişmesi sonucu yaklaşık
4 puan oynatıyor.
""")

# ---------------------------------------------------------------- 10
md("## 10. Tahminlerim tuttu mu? + etik ve risk değerlendirmesi")
kod(r"""
display(pd.DataFrame([
    ["Telefon: alkış/ıslık doğruluğu", "%100", f"%{100 * TEL['tur']:.1f}"],
    ["Telefon: yön doğruluğu", "~%33 (şans)", f"%{100 * TEL['yon']:.1f}"],
    ["Telefon: en önemli öznitelik", "Süre", "tepe_faktor (ağacın kökü, bölüm 3)"],
    ["Arduino: yön doğruluğu", "%70–90", f"%{100 * SONUC[('yon', SECIM['yon'])]:.1f}"],
    ["Arduino: yön için en önemli öznitelik", "Varış zamanı farkı", "zaman farkı grubu (bölüm 6)"],
    ["Arduino: en çok karışacak yönler", "Hepsi eşit karışır", "ön ile yanlar (bölüm 5)"],
    ["Arduino: alkış/ıslık doğruluğu", "99", f"%{100 * SONUC[('tur', SECIM['tur'])]:.1f}"],
    ["Arduino: alkış/ıslık için en önemli öznitelik", "frekans", "tepe_faktor"],
], columns=["Soru", "Tahminim", "Sonuç"]))
""")
md("""
**Nerede yanıldım, neden?**
- Türü en iyi ayıranın **frekans** olacağını düşünmüştüm, oysa **tepe faktörü** çıktı. Arduino'da `zcr_hz` (sıfır
  geçişinden frekans) alkışta ve ıslıkta birbirine yakın çıktı (ortanca 1715 ve 1320 Hz, bölüm 4). Muhtemel neden:
  ıslık sessizliğin yalnız ~11 dB üstünde, bu yüzden sıfır geçişlerinin bir kısmı gürültüden geliyor. Sesin sivriliği
  ise bundan çok az etkileniyor.
- Telefonda en önemli özniteliğin **süre** olacağını düşünmüştüm. Süre de ayırıyor (ortanca alkış 230 ms, ıslık
  950 ms) ama ağaç kökte tepe faktörünü seçti: o tek eşikle bütün olayları ayırabiliyor.
- "Hepsi eşit karışır" demiştim; karışma ön ile yanlar arasında toplandı, sol ile sağ az karıştı. Ön, ikisinin
  arasında olduğu için en belirsiz yön.
- Yön doğruluğu ve en önemli öznitelik tahminim tuttu. Ancak zaman farkının neden işe yaradığı düşündüğümden farklı:
  ölçülen gecikme fiziksel varış süresinden büyük (bölüm 6).

**Etik ve risk:**
- **Mahremiyet:** Cihaz sürekli dinliyor. Ses kaydı tutmuyor, konuşmayı tanımıyor; yalnız 11 sayı ve sesin ilk
  19 ms'si hesaplanıyor. Veri setinde konuşma yok, kişisel bilgi yok. Yine de "dinleyen cihaz" izlenimi verdiği için
  bir ortamda kullanılacaksa insanlara söylenmeli.
- **Genelleme:** Model tek bir kişinin alkış ve ıslığıyla, tek bir odada eğitildi. Başka bir odada (farklı yankı),
  başka bir kişide ya da başka mikrofon ayarında doğruluk düşer. Potlar değişirse model yeniden eğitilmeli.
- **Yanlış tetikleme:** Kapı çarpması, bir eşyanın düşmesi alkış sanılabilir. Kart en zayıf eğitim sesinden zayıf
  seslere karar vermiyor; ama güçlü ve ani her ses bir alkış gibi davranabilir. Kafa yalnız bakış yönünü değiştirdiği
  için yanlış kararın bedeli düşük; aynı yöntem bir kapıyı ya da makineyi çalıştırsaydı bu risk kabul edilemezdi.
- **Güvenlik:** Düzenek düşük gerilimle çalışıyor (Arduino USB'den 5 V, servo 4 × AA pilden 6 V). Pillerin uçları
  kısa devre yapmamalı; servo küçük ama döner parçaya parmak sıkışabilir.
""")

# ---------------------------------------------------------------- 11
md("""
## 11. İş bölümü ve yapay zekâ kullanım beyanı

**İş bölümü:** Proje tek kişilik; düzeneği kurma, telefon ve Arduino kayıtları, mikrofon ayarı, saha testi ve elle
tahmin bana ait.

**Yapay zekâ kullanımı:** Bir yapay zekâ asistanını Arduino ve Python kodlarının yazımında, hata ayıklamada ve defterin
düzenlenmesinde yardımcı olarak kullandım.
""")

# ---------------------------------------------------------------- ozet
md("### Özet tablosu (0. bölümün değerleri)")
kod(r"""
OZET = pd.DataFrame([
    ["Telefon modeli doğruluğu", f"tür %{100 * TEL['tur']:.0f}, yön %{100 * TEL['yon']:.0f}",
     "Telefon modeli -> Arduino verisi", f"tür %{100 * DUSUS['tur']:.0f}, yön %{100 * DUSUS['yon']:.0f}"],
    ["En iyi Arduino modeli", f"yön: MLP %{100 * SONUC[('yon', SECIM['yon'])]:.0f}, tür: ağaç %{100 * SONUC[('tur', SECIM['tur'])]:.0f}",
     f"Gömülü model saha testi ({len(saha)} deneme)", f"yön %{100 * yd:.0f}, tür %{100 * td:.0f}"],
], columns=["", "", " ", "  "])
display(OZET)
""")


def yaz(yol):
    nb = {"nbformat": 4, "nbformat_minor": 5,
          "metadata": {"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"},
                       "language_info": {"name": "python"}},
          "cells": []}
    for i, (tip, metin) in enumerate(HUCRELER):
        h = {"cell_type": tip, "id": f"h{i:02d}", "metadata": {}, "source": metin}
        if tip == "code":
            h.update(outputs=[], execution_count=None)
        nb["cells"].append(h)
    yol.write_text(json.dumps(nb, ensure_ascii=False, indent=1))
    print("yazildi:", yol)


if __name__ == "__main__":
    yaz(KOK / "defter" / "sese_donen_kafa.ipynb")
    if "--dene" in sys.argv:
        import matplotlib
        matplotlib.use("Agg")
        import os
        os.chdir(KOK / "defter")
        import types
        sahte = types.ModuleType("IPython.display")          # yerelde IPython yok: ekrana yaz
        sahte.display = lambda *a, **k: print(*[getattr(x, "to_string", lambda: x)() for x in a])
        sahte.Image = lambda filename=None, **k: f"[foto: {filename}]"
        sahte.Markdown = lambda m: m
        ip = types.ModuleType("IPython"); ip.get_ipython = lambda: None; ip.version_info = (9, 0)
        sys.modules["IPython"] = ip; sys.modules["IPython.display"] = sahte
        ns = {}
        for tip, metin in HUCRELER:
            if tip == "code":
                exec(compile(metin, "hucre", "exec"), ns)
