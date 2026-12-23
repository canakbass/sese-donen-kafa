# Sese dönen kafa

İki mikrofonla sesin soldan, önden ya da sağdan geldiğini bulan ve servo üstündeki kafayı o yöne çeviren bir
Arduino Uno projesi. Aynı anda sesin alkış mı ıslık mı olduğunu da ayırt eder; ıslıkta LED ayrıca yanıp söner.
Kararı kartın içindeki küçük modeller verir. Bilgisayar yalnız veri toplarken, eğitirken ve test sonuçlarını
yazarken gerekir.

Yapay Zekâ dersi final ödevi (Proje 10) olarak hazırlandı.

![Düzenek](foto/devreler.jpeg)

## Nasıl çalışır

1. Kart iki mikrofonu 100 µs'de bir okur ve sessizlik seviyesini sürekli izler.
2. Ses başlayınca 19,2 ms'lik ham pencere ayırır, ses bitince 11 öznitelik hesaplar: ses biçimi (süre, seviye,
   tepe faktörü, sıfır geçişi), iki mikrofon arasındaki şiddet farkı ve zaman farkı.
3. Yönü küçük bir sinir ağı (11 → 8 → 3), türü bir karar ağacı bulur.
4. Kafa sesin yönüne döner, 1,5 saniye bakar, ortaya döner ve yeniden dinler. Dönerken dinlemez.

Öznitelikleri veri toplarken de canlı çalışırken de aynı kod (`arduino/kafa/ozellik.h`) hesaplar.

## Bağlantı

Malzeme: Arduino Uno, 2 × KY-038 ses modülü, mikro servo (MG90S), LED, 220 Ω direnç, 4 × AA pil.
Mikrofonlar kafanın iki yanında, aralarında 4 cm ve köpük blok var.

| Parça | Uç | Arduino |
|---|---|---|
| Sol KY-038 | A0 | A1 |
| Sağ KY-038 | A0 | A0 |
| Servo | sinyal | D10 |
| Servo | + / − | 4 × AA pil / GND (toprak Arduino ile ortak) |
| LED + 220 Ω | anot | D6 |
| Mikrofonlar | + / − | 5V / GND |

## Çalıştırma

Hazır modeli karta yüklemek için `arduino/kafa/kafa.ino` dosyasını Arduino IDE ile aç ya da:

    arduino-cli core install arduino:avr
    arduino-cli lib install Servo
    arduino-cli compile --upload -p /dev/ttyACM0 -b arduino:avr:uno arduino/kafa

Mikrofonların yeri ya da hassasiyeti farklıysa modelin yeni düzenekle eğitilmesi gerekir. Bunun için bilgisayar
tarafını kur ve menüyü aç (Linux; menü sanal ortamı `.venv` klasöründe arar):

    python3 -m venv .venv
    .venv/bin/pip install -r requirements.txt
    python3 basla.py

Menünün adımları: mikrofon ayarı, veri toplama (150 ses), eğitim ve karta yükleme, saha testi (24 deneme),
Kaggle klasörünü hazırlama. Veri toplama, `veri/arduino_v2` içinde kayıt varsa onu tamamlanmış sayar; baştan
başlamak için o klasörün adını değiştir.

Kart olmadan denenebilenler:

    .venv/bin/python kod/egit.py --kartsiz          # model.h ve sonuclar/ dosyalarını yeniden yazar
    .venv/bin/python test/uctan_uca.py /tmp/deneme  # sahte kart ve yapay sesle bütün adımlar (g++ ister)

## Sonuçlar

| Ölçüm | Yön (şans %33) | Tür (şans %50) |
|---|---|---|
| Eğitimde görülmemiş kayıt turunda (150 ses, 5 tur) | %84 | %98,7 |
| Saha testi, model karttayken (24 yeni deneme) | %75 (18/24) | %88 (21/24) |

Yön için en çok işe yarayan bilgi iki mikrofon arasındaki zaman farkı: çıkarılınca doğruluk %67'ye iniyor.
Ayrıntılar `sonuclar/egitim_raporu.txt` dosyasında ve [Kaggle defterinde](https://www.kaggle.com/code/canakbasss/proje-10-sese-donen-kafa),
verinin düzenlenmiş hâli [Kaggle veri setinde](https://www.kaggle.com/datasets/canakbasss/sese-donen-kafa).

## Sınırlar

- Veri tek kişinin alkış ve ıslığından oluşuyor. Başka kişide, odada ya da mikrofon ayarında sınanmadı.
- Yalnız üç yön var; açı kestirmez, arkadan gelen ses için sınıf yok.
- Saha testi 24 deneme ve tek sefer. İki denemede kart sesi hiç algılamadı; bunlar yanlış sayıldı.
- Ölçülen gecikme, 4 cm'lik aralığın izin verdiği en fazla ~117 µs'yi aşabiliyor. Yani saf varış farkı değil;
  model onu yalnız bir ipucu olarak kullanıyor.

## Klasörler

| Yol | İçerik |
|---|---|
| `arduino/kafa` | Asıl yazılım, öznitelik hesabı ve eğitilmiş model (`model.h`) |
| `arduino/` (diğerleri) | Önceki sürümler ile servo, voltaj ve donanım denemeleri |
| `kod/` | Menüdeki adımlar: `mikrofon_ayari`, `veri_topla`, `egit`, `saha`, `kaggle_paketi`; ortak kod `ortak.py`. Kalanı ilk sürümün ve denemelerin betikleri |
| `veri/arduino_v2` | Modelin eğitildiği 150 ses: öznitelikler ve ham pencereler |
| `veri/telefon` | Telefonla (Phyphox) yapılan ilk kayıtlar; protokolü `veri/PROTOKOL_telefon.md` |
| `veri/` (diğerleri) | Eski mikrofonla ve deneme amaçlı alınan kayıtlar |
| `sonuclar/` | Eğitim raporu, Python–Arduino karşılaştırması, saha testi |
| `defter/` | Kaggle defteri, eğitimden önceki tahminler, elle hesaplanan örnek |
| `phyphox/` | Telefon kayıtlarında kullanılan Phyphox deneyi |
| `test/` | Kartsız benzetim ve modelin C ile Python kararlarını karşılaştıran sınama |
