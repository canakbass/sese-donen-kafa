"""5) Kaggle'a konacak klasoru hazirlar (kaggle/). Hicbir sey YUKLEMEZ."""
import json
import shutil

import pandas as pd

from ortak import KOK, SONUC, VERI, YAZILIM

HEDEF = KOK / "kaggle"
FOTO = {"devreler.jpeg": "foto_kurulum.jpg", "kafa yakından.jpeg": "foto_kafa.jpg", "cetvelli.jpeg": "foto_mikrofon_araligi.jpg", "elle_tahmin.jpeg": "foto_elle_tahmin.jpg"}

BENIOKU = """# Sese dönen kafa: iki mikrofonla yön ve alkış/ıslık verisi

Arduino Uno'ya bağlı iki KY-038 ses modülü (aralarında 4 cm, yanlara bakıyor, arada köpük blok) ve bir telefonla kaydedilmiş alkış ve ıslıklar.
Amaç: sesin soldan, önden ya da sağdan geldiğini ve alkış mı ıslık mı olduğunu küçük bir modelle bulup servoyu
sesin yönüne döndürmek.

| Dosya | İçerik |
|---|---|
| `telefon_<no>_<yön>_<tür>.csv` | Telefonun ham ölçümleri (Phyphox, yaklaşık 30 ms'lik dilimler); her dosya bir yön ve ses türü |
| `telefon_olaylar.csv` | Telefon kayıtlarından çıkarılan ses olayları |
| `arduino_olaylar.csv` | Arduino'nun hesapladığı öznitelikler; her satır bir ses |
| `arduino_pencereler.csv` | Aynı seslerin ham örnekleri: sol ve sağ mikrofondan 192'şer örnek, 100 µs arayla |
| `mikrofon_ayari.csv` | Kayıttan önceki hassasiyet ayarı ölçümleri |
| `saha_*.csv` | Model karttayken yapılan yeni denemeler |
| `parite_10_ornek.csv` | Aynı 10 örnekte Python ve Arduino kararı |
| `foto_*.jpg` | Düzeneğin fotoğrafları ve elle tahmin kâğıdı (`foto_elle_tahmin.jpg`) |
| `kafa.ino`, `ozellik.h`, `model.h` | Arduino yazılımı, öznitelik hesabı ve eğitilmiş model |

Arduino kaydı: 5 tur × 3 yön × (5 alkış + 5 ıslık) = 150 ses; 1., 3. ve 5. tur 100 cm, 2. ve 4. tur 50 cm.
Saha testinde uzaklık sabit tutulmadı; `saha_*.csv` içindeki `mesafe_cm` yaklaşık değerdir.

`arduino_olaylar.csv` sütunları: `yon` (sol/on/sag), `tur` (alkis/islik), `tur_no` (kayıt turu), `mesafe_cm`,
`kirpilan` (ölçüm sınırına çarpan örnek sayısı), `uzun` (2 saniyede kesildiyse 1), `sure_ms`, `seviye_db` ve `ort_seviye_db`
(sessizliğe göre), `tepe_faktor`, `zcr_hz` (sıfır geçişinden frekans), `ilk_fark_db`, `fark_db`, `tepe_fark_db`
(sol eksi sağ seviye), `gecikme_us` (artı: ses önce sola geldi), `ilinti_egim`, `ilinti`.

Ham örneklerin birimi ADC adımıdır ve sessizlik ortalaması çıkarılmıştır. Aynı turdaki kayıtlar birbirine benzer;
doğrulamada turları bölmeyin.
"""


def main():
    if HEDEF.exists():
        shutil.rmtree(HEDEF)
    HEDEF.mkdir(parents=True)
    for k in sorted((KOK / "veri" / "telefon").iterdir()):
        if k.is_dir():                                    # meta/ (telefonun modeli vb.) bilerek alinmaz
            shutil.copy(k / "Olaylar.csv", HEDEF / f"telefon_{k.name}.csv")   # Kaggle alt klasor atlar
    shutil.copy(KOK / "veri" / "telefon_olaylar.csv", HEDEF)
    eksik = []
    for kaynak, ad in [(VERI / "olaylar.csv", "arduino_olaylar.csv"), (VERI / "pencereler.csv", "arduino_pencereler.csv"),
                       (VERI / "mikrofon_ayari.csv", "mikrofon_ayari.csv"), (SONUC / "parite_10_ornek.csv", "parite_10_ornek.csv")]:
        if kaynak.exists():
            shutil.copy(kaynak, HEDEF / ad)
        else:
            eksik.append(ad)
    sahalar = sorted(SONUC.glob("saha_*.csv"))
    for s in sahalar:
        shutil.copy(s, HEDEF)
    if not sahalar:
        eksik.append("saha_*.csv")
    for kaynak, ad in FOTO.items():                    # konum/telefon bilgisi yok (kontrol edildi)
        if (KOK / "foto" / kaynak).exists():
            shutil.copy(KOK / "foto" / kaynak, HEDEF / ad)
    for s in YAZILIM.iterdir():
        shutil.copy(s, HEDEF)
    (HEDEF / "README.md").write_text(BENIOKU)
    (HEDEF / "dataset-metadata.json").write_text(json.dumps(
        {"title": "Sese dönen kafa: yön ve alkış-ıslık", "id": "canakbasss/sese-donen-kafa",
         "licenses": [{"name": "CC-BY-4.0"}]}, ensure_ascii=False, indent=2))
    for f in sorted(HEDEF.rglob("*.csv")):
        print(f"  {f.relative_to(HEDEF)}: {len(pd.read_csv(f))} satır")
    print(f"\nHazır: {HEDEF}\n" + (f"Henüz olmayanlar: {', '.join(eksik)}" if eksik else "Eksik dosya yok."))


if __name__ == "__main__":
    main()
