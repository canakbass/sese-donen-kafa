/*
  Sese donen kafa - CANLI yazilim (Arduino Uno). Bilgisayar gerekmez (yalniz guc).
  Baglanti: sol KY-038 A0->A1 | sag KY-038 A0->A0 | servo D10 | LED (220 ohm) D6
  Ornekleme kafa_kayit ile AYNI: 1.1 V ref, on bolucu 32, kanal degisiminde ilk okuma atilir,
  10 ms bloklar, dc yavas izlenir.

  Dongu:
   1. Dinle. Olay baslangici: iki kanalin buyuk tepesi >= ESIK_KAT x (sessizlik tepesi)
      (tepe, 10 ms rms'den 1-5 dB daha iyi ayiriyor; 12 Aralik olcumu).
   2. Ilk ILK_BLOK blogun (20 ms) enerjisini topla; olayin sonunu yine bekle
      (250 ms sessizlik ya da 1.5 s) ki yanki ikinci olay sanilmasin.
      12 Aralik: egitimde olaylarin 76/79'u 10-20 ms (yalniz dogrudan ses); canli surum
      once tum olayi (yanki dahil, 410 ms'ye kadar) topluyordu. Yanki her yonden gelir ve
      daha duyarli sol mikrofonda birikir -> sag alkislar "sol"a kayiyordu. Egitimle ayni
      olsun diye karar ilk 20 ms'den verilir.
   3. fark_db = 10 log10(E_sol / E_sag)  ->  karar agaci (12 Aralik, 79 alkis, CV %77):
        fark_db <= 4.31  -> SAG
        fark_db <= 8.14  -> ON
        aksi             -> SOL
      (agacin 8.14-8.62 arasina tek olay icin actigi dal alinmadi.)
   4. Kafa o yone yumusakca doner, 2 s bakar, ortaya doner. Hareket sirasinda ve sonrasinda
      DINLEME YOK (servo sesi ve titresimi olay sanilmasin).
  Seri 500000 baud: her olayda bir satir (elle izleme ve saha testi kaydi icin).
*/
#include <Servo.h>
#include <EEPROM.h>

const uint8_t PIN_SOL = A1, PIN_SAG = A0;
const uint8_t PIN_SERVO = 10, PIN_LED = 6;
const int US_MIN = 400, US_MAX = 2600;
const int US_SOL = 544, US_ORTA = 1472, US_SAG = 2400;   // 0 / 90 / 180 derece
const float ESIK_SAG_DB = 4.31, ESIK_ON_DB = 8.14;        // karar agaci esikleri
const uint8_t ESIK_KAT = 4;          // olay: tepe >= 4 x sessizlik tepesi (~+12 dB)
const uint8_t ESIK_MIN = 14;         // ... ve en az 14 ADC birimi
const uint8_t SESSIZ_BLOK = 25;      // 250 ms sessizlik -> olay bitti
const uint16_t EN_UZUN_BLOK = 150;   // 1.5 s
const uint16_t BAKMA_MS = 2000;
const uint8_t ILK_BLOK = 2;          // karar icin ilk 20 ms

Servo servo;
int usSimdi = US_ORTA;
int32_t dc0, dc1;                    // x16 sabit nokta
uint16_t tabanPk16 = 5 * 16;         // sessizlik tepesi, x16, yavas izlenir

struct Blok { int pk0, pk1; uint32_t q0, q1; };   // 10 ms blok ozeti

static inline int oku(uint8_t pin) { analogRead(pin); return analogRead(pin); }

void konumKaydet(int us) { usSimdi = us; EEPROM.update(0, 0xA5); EEPROM.put(1, us); }

void git(int hedef) {
  int bas = usSimdi, fark = hedef - bas;
  if (!fark) return;
  servo.writeMicroseconds(bas);
  servo.attach(PIN_SERVO, US_MIN, US_MAX);
  servo.writeMicroseconds(bas);
  delay(40);
  uint32_t sure = (uint32_t)abs(fark) / 2; if (sure < 150) sure = 150;   // ~200 derece/s
  uint32_t t0 = millis();
  while (millis() - t0 < sure) {
    float k = (1.0 - cos(PI * (float)(millis() - t0) / sure)) / 2.0;
    servo.writeMicroseconds(bas + (int)(fark * k));
    delay(20);
  }
  servo.writeMicroseconds(hedef);
  delay(350);
  servo.detach();
  konumKaydet(hedef);
}

// bir 10 ms blok: tepe ve kare toplami (dc'ye gore), dc'yi gunceller
Blok blokOku() {
  Blok b = {0, 0, 0, 0};
  int o0 = dc0 >> 4, o1 = dc1 >> 4;
  int32_t t0s = 0, t1s = 0; uint16_t k = 0;
  uint32_t bitis = micros() + 10000UL;
  while ((int32_t)(micros() - bitis) < 0) {
    int ha = oku(PIN_SOL), hb = oku(PIN_SAG);
    int a = ha - o0, c = hb - o1;
    t0s += ha; t1s += hb;
    if (abs(a) > b.pk0) b.pk0 = abs(a);
    if (abs(c) > b.pk1) b.pk1 = abs(c);
    b.q0 += (int32_t)a * a; b.q1 += (int32_t)c * c;
    k++;
  }
  if (k) { dc0 += (t0s * 16 / k - dc0) / 16; dc1 += (t1s * 16 / k - dc1) / 16; }
  return b;
}

void dcBaslat() {
  int32_t s0 = 0, s1 = 0; uint16_t n = 0;
  uint32_t t0 = millis();
  while (millis() - t0 < 200) { s0 += oku(PIN_SOL); s1 += oku(PIN_SAG); n++; }
  dc0 = s0 * 16 / n; dc1 = s1 * 16 / n;
  for (uint8_t i = 0; i < 30; i++) blokOku();      // 300 ms: dc otursun
}

void setup() {
  Serial.begin(500000);
  pinMode(PIN_LED, OUTPUT);
  ADCSRA = (ADCSRA & 0xF8) | 0x05;
  analogReference(INTERNAL);
  for (uint8_t i = 0; i < 50; i++) { analogRead(PIN_SOL); delay(2); }
  if (EEPROM.read(0) == 0xA5) { EEPROM.get(1, usSimdi); usSimdi = constrain(usSimdi, US_MIN, US_MAX); }
  git(US_ORTA);
  dcBaslat();
  for (uint8_t i = 0; i < 2; i++) { digitalWrite(PIN_LED, HIGH); delay(150); digitalWrite(PIN_LED, LOW); delay(150); }
  Serial.println(F("#HAZIR kafa_don: alkisla, kafa sese donsun"));
  Serial.println(F("#COLS=no,sure_ms,tepe_sol,tepe_sag,E_sol,E_sag,fark_db,fark_tum_db,karar"));
}

uint16_t olayNo = 0;

void loop() {
  Blok b = blokOku();
  int pk = max(b.pk0, b.pk1);
  int esik = max((int)(tabanPk16 * ESIK_KAT / 16), (int)ESIK_MIN);
  if (pk < esik) {                                   // sessizlik: tabani yavas izle
    tabanPk16 += ((int)pk * 16 - (int)tabanPk16) / 32;
    return;
  }
  // ---- olay ----
  digitalWrite(PIN_LED, HIGH);
  float e0 = b.q0, e1 = b.q1;          // ilk ILK_BLOK blok (karar)
  float t0e = b.q0, t1e = b.q1;        // tum olay (yalniz kayit icin)
  int tp0 = b.pk0, tp1 = b.pk1;
  uint16_t blok = 1, sessiz = 0;
  int bitisEsik = max(esik / 2, 8);
  while (sessiz < SESSIZ_BLOK && blok < EN_UZUN_BLOK) {
    Blok c = blokOku(); blok++;
    if (max(c.pk0, c.pk1) >= bitisEsik) {
      sessiz = 0; t0e += c.q0; t1e += c.q1;
      if (blok <= ILK_BLOK) { e0 += c.q0; e1 += c.q1; }
      if (c.pk0 > tp0) tp0 = c.pk0; if (c.pk1 > tp1) tp1 = c.pk1;
    } else sessiz++;
  }
  float farkDb = 10.0 * log10((e0 + 1.0) / (e1 + 1.0));
  float farkTum = 10.0 * log10((t0e + 1.0) / (t1e + 1.0));
  const __FlashStringHelper* karar; int hedef;
  if (farkDb <= ESIK_SAG_DB)      { karar = F("SAG"); hedef = US_SAG; }
  else if (farkDb <= ESIK_ON_DB)  { karar = F("ON");  hedef = US_ORTA; }
  else                            { karar = F("SOL"); hedef = US_SOL; }
  Serial.print(++olayNo); Serial.print(',');
  Serial.print((blok - sessiz) * 10); Serial.print(',');
  Serial.print(tp0); Serial.print(','); Serial.print(tp1); Serial.print(',');
  Serial.print(e0, 0); Serial.print(','); Serial.print(e1, 0); Serial.print(',');
  Serial.print(farkDb, 2); Serial.print(',');
  Serial.print(farkTum, 2); Serial.print(',');
  Serial.println(karar);
  // ---- don, bak, ortaya don (bu sirada dinleme yok) ----
  if (hedef != US_ORTA) {
    git(hedef);
    delay(BAKMA_MS);
    git(US_ORTA);
  } else {
    for (uint8_t i = 0; i < 3; i++) { digitalWrite(PIN_LED, LOW); delay(120); digitalWrite(PIN_LED, HIGH); delay(120); }
  }
  digitalWrite(PIN_LED, LOW);
  delay(300);
  dcBaslat();                                        // servo sonrasi dc ve taban yeniden otursun
}
