/*
  SESE DONEN KAFA - tek yazilim (Arduino Uno). Ayar, veri toplama ve canli karar burada.
  Baglanti: sol KY-038 A0->A1 | sag KY-038 A0->A0 | servo D10 | LED (220 ohm) D6

  Acilinca CANLI calisir, bilgisayar gerekmez:
    dinle -> ozellikleri hesapla -> model karar versin -> kafa donsun (islikta LED de yanip soner)
    -> ortaya don -> yeniden dinle
  Bilgisayardan komut (500000 baud, satir sonu \n):
    K canli karar   T veri toplama (servo durur, ham pencere de gonderilir)   L seviye ekrani
    R5 / R1  ADC referansi 5 V / 1.1 V (EEPROM'da kalir)      D durum
    O kafayi ortala     B LED ile "basla" isareti     X f1 .. f11  modele elle ozellik ver
  Cikti satirlari:  #... bilgi | O,... olay | W,... ham pencere | L,... seviye | X,... karar
*/
#include "Arduino.h"
#include <EEPROM.h>
#include <Servo.h>
#include "ozellik.h"
#include "model.h"

const uint8_t KANAL_SOL = 1, KANAL_SAG = 0;          // A1, A0
const uint8_t PIN_SERVO = 10, PIN_LED = 6;
const int US_SOL = 544, US_ORTA = 1472, US_SAG = 2400, US_MIN = 400, US_MAX = 2600;
const uint16_t BAKMA_MS = 1500;

const float SESLI_KAT = 2.5f;       // blok gucu tabanin 2.5 kati (4 dB): sesli
const float EN_AZ_KAT = 4.0f;       // en guclu blok en az 6 dB ustte degilse ses sayilmaz (parazit)
const uint8_t TON_BLOK = 4;         // 40 ms kesintisiz sesli: islik gibi yumusak baslayan ses
const uint8_t SESSIZ_BLOK = 25;     // 250 ms sessizlik: olay bitti (telefonla ayni)
const uint16_t EN_UZUN_BLOK = 200;  // 2 s

Servo servo;
int usSimdi = US_ORTA;
char kip = 'K';
bool ref5 = true;
uint16_t vccMv = 5000, olayNo = 0, gecikenCift = 0;

int16_t halka0[PENCERE], halka1[PENCERE];
uint8_t yer = 0;
enum { BOS, TETIK, DONDU };
uint8_t halkaDurum = BOS, kalan = 0, asim = 0;
bool dinle = false;                 // false iken tetik aranmaz (taban otururken)

float dc0 = 512, dc1 = 512, guc0 = 1, guc1 = 1;       // sessizlik ortalamasi ve gucu
int16_t esik0 = 20, esik1 = 20;

// v0, v1: blok ortalamasi cikarilmis kare toplami. Voltajdaki yavas kayma (LED, besleme) ses sayilmaz.
struct Blok { float q0, q1, v0, v1; int32_t t0, t1; int16_t p0, p1; uint8_t sifir, kirp0, kirp1; };

#ifndef BENZETIM
static inline uint16_t cevir(uint8_t kanal) {
  ADMUX = (ref5 ? _BV(REFS0) : (_BV(REFS1) | _BV(REFS0))) | kanal;
  ADCSRA |= _BV(ADSC);
  while (ADCSRA & _BV(ADSC)) {}
  return ADC;
}
void olcumHazirla() {
  ADCSRA = _BV(ADEN) | _BV(ADPS2);                    // on bolucu 16: bir donusum ~14 us
  TCCR2A = _BV(WGM21); TCCR2B = _BV(CS21); OCR2A = CIFT_US * 2 - 1;   // Timer2: 100 us'lik adim
  TIFR2 = _BV(OCF2A);
}
static inline void adimBekle(bool say) {
  if (say && (TIFR2 & _BV(OCF2A))) gecikenCift++;     // bir ornegin islemi 100 us'yi asti
  while (!(TIFR2 & _BV(OCF2A))) {}
  TIFR2 = _BV(OCF2A);
}
void adimSifirla() { TCNT2 = 0; TIFR2 = _BV(OCF2A); }
uint16_t vccOku() {
  ADCSRA = _BV(ADEN) | 0x07;
  ADMUX = _BV(REFS0) | 0x0E;                          // 1.1 V iç referansi Vcc'ye gore olc
  delay(5);
  for (uint8_t i = 0; i < 3; i++) { ADCSRA |= _BV(ADSC); while (ADCSRA & _BV(ADSC)) {} }
  uint16_t r = ADC;
  return r ? 1125300UL / r : 0;
}
#endif

// 10 ms dinle; halka tamponu doldur, ani sesi ornek duzeyinde yakala
void blokOku(Blok &b) {
  uint32_t q0 = 0, q1 = 0; int32_t t0 = 0, t1 = 0;
  int16_t p0 = 0, p1 = 0; uint8_t z = 0, k0 = 0, k1 = 0;
  const int16_t d0 = lroundf(dc0), d1 = lroundf(dc1);
  static bool art0 = false, art1 = false;
  static int16_t orta0 = 0, orta1 = 0;              // onceki blogun ortalamasi: sifir gecisi buna gore
  for (uint8_t i = 0; i < BLOK_CIFT; i++) {
    adimBekle(i > 1);                                 // blok arasi hesap sayilmaz
    cevir(KANAL_SOL); uint16_t h0 = cevir(KANAL_SOL); // kanal degisince ilk okuma atilir
    cevir(KANAL_SAG); uint16_t h1 = cevir(KANAL_SAG);
    if (h0 >= 1021 || h0 <= 2) k0++;
    if (h1 >= 1021 || h1 <= 2) k1++;
    int16_t a = h0 - d0, c = h1 - d1;
    if (halkaDurum != DONDU) {
      halka0[yer] = a; halka1[yer] = c;
      if (++yer == PENCERE) yer = 0;
    }
    int16_t ma = a < 0 ? -a : a, mc = c < 0 ? -c : c;
    if (ma > p0) p0 = ma;
    if (mc > p1) p1 = mc;
    if (ma >= esik0 || mc >= esik1) {
      if (halkaDurum == BOS && dinle) { halkaDurum = TETIK; kalan = PENCERE - ONCE; asim = 0; }
      if (asim < 255) asim++;
    }
    if (halkaDurum == TETIK) {
      if (--kalan == 0) halkaDurum = DONDU;
      else if (kalan == PENCERE - ONCE - 32 && asim < 3) halkaDurum = BOS;  // tek tuk parazit
    }
    q0 += (int32_t)a * a; q1 += (int32_t)c * c;
    t0 += a; t1 += c;
    bool y0 = a > orta0, y1 = c > orta1;
    if (y0 != art0) z++;
    if (y1 != art1) z++;
    art0 = y0; art1 = y1;
  }
  b.q0 = q0; b.q1 = q1; b.t0 = t0; b.t1 = t1; b.p0 = p0; b.p1 = p1;
  b.v0 = q0 - (float)t0 * t0 / BLOK_CIFT; b.v1 = q1 - (float)t1 * t1 / BLOK_CIFT;
  orta0 = t0 / BLOK_CIFT; orta1 = t1 / BLOK_CIFT;
  b.sifir = z; b.kirp0 = k0; b.kirp1 = k1;
}

void sessizligiIzle(const Blok &b, float hiz) {
  dc0 += b.t0 / (float)BLOK_CIFT * hiz * 4; dc1 += b.t1 / (float)BLOK_CIFT * hiz * 4;
  guc0 += (b.v0 / BLOK_CIFT - guc0) * hiz; guc1 += (b.v1 / BLOK_CIFT - guc1) * hiz;
  if (guc0 < 1.0f) guc0 = 1.0f;               // 1 olcum adimindan kucuk gurultu sayilmaz
  if (guc1 < 1.0f) guc1 = 1.0f;
  esik0 = max(5, (int)(5 * sqrtf(guc0) + 1)); esik1 = max(5, (int)(5 * sqrtf(guc1) + 1));
}

void tabanOlc() {                                     // ~0.7 s: dc ve sessizlik gucu
  Blok b;
  dinle = false; halkaDurum = BOS;
  adimSifirla();
  for (uint8_t i = 0; i < 12; i++) { blokOku(b); dc0 += b.t0 / (float)BLOK_CIFT; dc1 += b.t1 / (float)BLOK_CIFT; }
  // sessizlik gucu: 50 blogun en sessiz yarisina yakin kalsin diye buyuk degerler kirpilir
  guc0 = guc1 = 1e9;
  for (uint8_t i = 0; i < 50; i++) {
    blokOku(b);
    float a = b.v0 / BLOK_CIFT, c = b.v1 / BLOK_CIFT;
    guc0 = a < guc0 ? (guc0 > 1e8 ? a : guc0 + (a - guc0) / 4) : guc0 + (min(a, guc0 * 1.5f) - guc0) / 16;
    guc1 = c < guc1 ? (guc1 > 1e8 ? c : guc1 + (c - guc1) / 4) : guc1 + (min(c, guc1 * 1.5f) - guc1) / 16;
  }
  sessizligiIzle(b, 0);
  halkaDurum = BOS; dinle = true; gecikenCift = 0;
  adimSifirla();
}

void git(int hedef) {                                 // yumusak, ~200 derece/s; varinca birak
  int bas = usSimdi, fark = hedef - bas;
  servo.writeMicroseconds(bas);
  servo.attach(PIN_SERVO, US_MIN, US_MAX);
  servo.writeMicroseconds(bas);
  delay(40);
  uint32_t sure = max(150, abs(fark) / 2), t0 = millis(), t;
  while ((t = millis() - t0) < sure) {
    servo.writeMicroseconds(bas + (int)(fark * (1.0f - cosf(PI * (float)t / sure)) / 2.0f));
    delay(20);
  }
  servo.writeMicroseconds(hedef);
  delay(350);
  servo.detach();
  usSimdi = hedef;
  EEPROM.update(0, 0xA5); EEPROM.put(1, usSimdi);
}

void yanSon(uint8_t kez, uint16_t ms) {
  while (kez--) { digitalWrite(PIN_LED, HIGH); delay(ms); digitalWrite(PIN_LED, LOW); delay(ms); }
}

void referansKur() {
  #ifndef BENZETIM
  vccMv = vccOku();
  olcumHazirla();
  #endif
  for (uint8_t i = 0; i < 20; i++) { cevir(KANAL_SOL); delay(5); }      // referans otursun
}

void durumYaz() {
  Serial.print(F("#HAZIR kip=")); Serial.print(kip);
  Serial.print(F(" ref=")); Serial.print(ref5 ? 5 : 1);
  Serial.print(F(" vcc=")); Serial.print(vccMv);
  Serial.print(F(" model=")); Serial.print(MODEL_VAR);
  Serial.print(F(" geciken=")); Serial.println(gecikenCift);
}

void kararYaz(uint8_t y, uint8_t t) {
  Serial.print(y == 0 ? F("sol") : y == 1 ? F("on") : F("sag")); Serial.print(',');
  Serial.println(t == 0 ? F("alkis") : F("islik"));
}

void komutBak() {
  if (!Serial.available()) return;
  char c = Serial.read();
  if (c == '\n' || c == '\r' || c == ' ') return;
  if (c == 'K' || c == 'T' || c == 'L') { kip = c; tabanOlc(); durumYaz(); }
  else if (c == 'D') durumYaz();
  else if (c == 'R') {
    uint32_t t0 = millis();
    while (!Serial.available() && millis() - t0 < 500) {}
    ref5 = Serial.read() != '1';
    EEPROM.update(3, ref5 ? 5 : 1);
    referansKur(); tabanOlc(); durumYaz();
  }
  else if (c == 'O') { git(US_ORTA); tabanOlc(); durumYaz(); }
  else if (c == 'B') { yanSon(2, 200); tabanOlc(); Serial.println(F("#BASLA")); }
  else if (c == 'X') {
    float f[OZ_SAYI];
    Serial.println(F("#X"));                          // "gonder": seri tampon 64 bayt
    for (uint8_t i = 0; i < OZ_SAYI; i++) f[i] = Serial.parseFloat();
    Serial.print(F("X,")); kararYaz(yonTahmin(f), turTahmin(f));
  }
}

void seviyeYaz() {                                    // L kipi: 200 ms'de bir
  static uint8_t n = 0; static float q0, q1; static int16_t p0, p1; static uint16_t k0, k1;
  Blok b; blokOku(b);
  if (!n) { q0 = q1 = 0; p0 = p1 = 0; k0 = k1 = 0; }
  q0 += b.v0; q1 += b.v1; p0 = max(p0, b.p0); p1 = max(p1, b.p1); k0 += b.kirp0; k1 += b.kirp1;
  dc0 += b.t0 / (float)BLOK_CIFT / 8; dc1 += b.t1 / (float)BLOK_CIFT / 8;
  if (++n < 20) return;
  n = 0;
  Serial.print(F("L,"));
  Serial.print(dc0, 1); Serial.print(','); Serial.print(dc1, 1); Serial.print(',');
  Serial.print(sqrtf(q0 / (20.0f * BLOK_CIFT)), 2); Serial.print(','); Serial.print(sqrtf(q1 / (20.0f * BLOK_CIFT)), 2); Serial.print(',');
  Serial.print(p0); Serial.print(','); Serial.print(p1); Serial.print(',');
  Serial.print(k0); Serial.print(','); Serial.println(k1);
  adimSifirla();
}

void pencereYaz() {                                   // 2 x 192 ornek, once sol sonra sag
  Serial.print('W');
  for (uint8_t k = 0; k < 2; k++)
    for (uint8_t i = 0; i < PENCERE; i++) {
      Serial.print(','); Serial.print((k ? halka1 : halka0)[(uint16_t)(yer + i) % PENCERE]);
    }
  Serial.println();
}

void setup() {
  Serial.begin(500000);
  pinMode(PIN_LED, OUTPUT);
  ref5 = EEPROM.read(3) != 1;
  referansKur();
  if (EEPROM.read(0) == 0xA5) { EEPROM.get(1, usSimdi); usSimdi = constrain(usSimdi, US_MIN, US_MAX); }
  git(US_ORTA);
  tabanOlc();
  Serial.println(F("#OZELLIK=" OZ_ADLARI));
  durumYaz();
}

void loop() {
  komutBak();
  if (kip == 'L') { seviyeYaz(); return; }

  Blok b; blokOku(b);
  float taban = (guc0 + guc1) / 2, guc = (b.v0 + b.v1) / 2 / BLOK_CIFT;
  if (guc < SESLI_KAT * taban && halkaDurum == BOS) { sessizligiIzle(b, 1.0f / 64); return; }

  // ---- ses basladi: bitene kadar biriktir ----
  Birikim o = {0, 0, 0, 0, 0, 0, 0, 0, 0};
  uint16_t blok = 0, kirp = 0; uint8_t sessiz = 0, ardisik = 0; bool onay = false, sonlandi = false;
  while (!sonlandi) {
    guc = (b.v0 + b.v1) / 2 / BLOK_CIFT;
    if (guc >= SESLI_KAT * taban) {
      o.kare0 += b.v0; o.kare1 += b.v1; o.n += BLOK_CIFT; o.sifir += b.sifir;
      if (guc > o.enGuc) o.enGuc = guc;
      if (b.p0 > o.tepe0) o.tepe0 = b.p0;
      if (b.p1 > o.tepe1) o.tepe1 = b.p1;
      if (o.n == BLOK_CIFT) o.ilkBlok = blok;
      o.sonBlok = blok; kirp += b.kirp0 + b.kirp1;
      sessiz = 0; ardisik++;
    } else { sessiz++; ardisik = 0; }
    if (halkaDurum == DONDU) onay = true;
    if (ardisik >= TON_BLOK && halkaDurum != TETIK) { onay = true; halkaDurum = DONDU; }
    if (!onay && halkaDurum == BOS && sessiz >= 2) { halkaDurum = BOS; return; }   // parazit
    blok++;
    if (sessiz >= SESSIZ_BLOK || blok >= EN_UZUN_BLOK) sonlandi = true;
    else blokOku(b);
  }
  if (onay && o.n && o.enGuc >= EN_AZ_KAT * taban) {
    float f[OZ_SAYI];
    ozellikHesapla(o, taban, halka0, halka1, yer, f);
    uint8_t y = yonTahmin(f), t = turTahmin(f);
    bool yeterli = f[O_SEVIYE] >= MIN_SEVIYE_DB;
    Serial.print(F("O,")); Serial.print(++olayNo); Serial.print(',');
    Serial.print(kirp); Serial.print(','); Serial.print(blok >= EN_UZUN_BLOK ? 1 : 0); Serial.print(',');
    for (uint8_t i = 0; i < OZ_SAYI; i++) { Serial.print(f[i], 4); Serial.print(','); }
    if (kip == 'T') { Serial.println(F("-,-")); pencereYaz(); yanSon(1, 120); }   // LED: kaydedildi
    else if (!MODEL_VAR) Serial.println(F("model_yok,-"));
    else if (!yeterli) Serial.println(F("zayif,-"));
    else {
      kararYaz(y, t);
      Serial.flush();
      if (t == 1) yanSon(5, 60);                      // islik: ek tepki
      if (y != 1) { git(y == 0 ? US_SOL : US_SAG); delay(BAKMA_MS); git(US_ORTA); }
      else if (t == 0) yanSon(2, 120);
      delay(200);
      tabanOlc();
      Serial.println(F("#DINLIYOR"));
      return;
    }
  }
  if (blok >= EN_UZUN_BLOK) { tabanOlc(); return; }   // surekli ses: yeni sessizlik bu
  halkaDurum = BOS; adimSifirla();
}
