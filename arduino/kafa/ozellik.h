/*
  Oznitelikler: kayitta da canli kararda da AYNI fonksiyon calisir (Arduino hesaplar, Python
  yalniz kaydeder). Boylece egitimdeki sayi ile karttaki sayi ayrisamaz.

  Yonu "siddet mi zaman mi" belirliyor sorusuna burada karar verilmez; ikisi de modele verilir.
*/
#pragma once
#include <math.h>
#include <stdint.h>

const uint16_t CIFT_US = 100;      // bir (sol, sag) ornek cifti: 100 us -> kanal basina 10 kHz
const uint8_t  BLOK_CIFT = 100;    // 10 ms'lik blok
const uint8_t  PENCERE = 192;      // saklanan ham pencere: 19.2 ms
const uint8_t  ONCE = 32;          // ... bunun 3.2 ms'si tetikten once
const uint8_t  EN_LAG = 4;         // +-400 us (4 cm arayla en fazla ~117 us beklenir)

enum { O_SURE, O_SEVIYE, O_ORT_SEVIYE, O_TEPE_FAKTOR, O_ZCR,
       O_ILK_FARK, O_FARK, O_TEPE_FARK, O_GECIKME, O_ILINTI_EGIM, O_ILINTI, OZ_SAYI };
#define OZ_ADLARI "sure_ms,seviye_db,ort_seviye_db,tepe_faktor,zcr_hz,ilk_fark_db,fark_db,tepe_fark_db,gecikme_us,ilinti_egim,ilinti"

// Olayin sesli bloklari uzerinden birikenler (0 = sol, 1 = sag)
struct Birikim {
  float kare0, kare1;      // toplam (x - dc)^2
  float enGuc;             // en guclu blogun ortak gucu
  uint32_t n;              // ornek cifti
  uint16_t sifir;          // sifir gecisi (iki kanal toplami)
  int16_t tepe0, tepe1;    // en buyuk |x - dc|
  uint16_t ilkBlok, sonBlok;
};

static inline float desibel(float oran) { return 10.0f * log10f(oran); }

// s0, s1: PENCERE uzunlugunda halka tampon (dc cikarilmis); bas: en eski ornegin yeri
static void ozellikHesapla(const Birikim &b, float tabanGuc,
                           const int16_t *s0, const int16_t *s1, uint8_t bas, float *f) {
  // pencere ortalamasi cikarilir: voltajdaki kucuk kayma farklara karismasin
  int32_t m0 = 0, m1 = 0;
  for (uint8_t i = 0; i < PENCERE; i++) { m0 += s0[i]; m1 += s1[i]; }
  m0 = (m0 + PENCERE / 2) / PENCERE; m1 = (m1 + PENCERE / 2) / PENCERE;
  #define SOL(i) ((int32_t)s0[(uint16_t)(bas + (i)) % PENCERE] - m0)
  #define SAG(i) ((int32_t)s1[(uint16_t)(bas + (i)) % PENCERE] - m1)

  // --- sesin bicimi (telefondaki tanimlarla ayni) ---
  float ortGuc = (b.kare0 + b.kare1) / 2.0f / b.n;
  int16_t tepe = b.tepe0 > b.tepe1 ? b.tepe0 : b.tepe1;
  f[O_SURE] = (float)(b.sonBlok - b.ilkBlok + 1) * BLOK_CIFT * CIFT_US / 1000.0f;
  f[O_SEVIYE] = desibel(b.enGuc / tabanGuc);
  f[O_ORT_SEVIYE] = desibel(ortGuc / tabanGuc);
  f[O_TEPE_FAKTOR] = tepe / sqrtf(ortGuc);
  f[O_ZCR] = (float)b.sifir / 2.0f / b.n * (1000000.0f / CIFT_US) / 2.0f;

  // --- siddet farki: sol - sag, dB ---
  uint32_t i0 = 1, i1 = 1, t0 = 1, t1 = 1; int16_t p0 = 1, p1 = 1;
  for (uint8_t i = 0; i < PENCERE; i++) {
    int32_t a = SOL(i), c = SAG(i);
    t0 += a * a; t1 += c * c;
    if (i >= ONCE - 3 && i < ONCE + 22) { i0 += a * a; i1 += c * c; }   // ilk 2.5 ms: dogrudan ses
    int16_t ma = a < 0 ? -a : a, mc = c < 0 ? -c : c;
    if (ma > p0) p0 = ma;
    if (mc > p1) p1 = mc;
  }
  f[O_ILK_FARK] = desibel((float)i0 / i1);
  f[O_FARK] = desibel((float)t0 / t1);
  f[O_TEPE_FARK] = 2.0f * desibel((float)p0 / p1);

  // --- zaman farki: iki kanali kaydirarak benzet (pozitif = ses once SOLA geldi) ---
  const uint8_t a0 = ONCE - 4, a1 = ONCE + 44;
  float r[2 * EN_LAG + 1], e0 = 1, e1 = 1;
  for (uint8_t i = a0; i < a1; i++) { e0 += (float)(SOL(i) * SOL(i)); e1 += (float)(SAG(i) * SAG(i)); }
  float olcek = 1.0f / sqrtf(e0 * e1);
  uint8_t en = 1;
  for (uint8_t k = 0; k < 2 * EN_LAG + 1; k++) {
    int32_t t = 0;
    for (uint8_t i = a0; i < a1; i++) t += SOL(i) * SAG((int16_t)i + k - EN_LAG);
    r[k] = t * olcek;
  }
  for (uint8_t k = 1; k < 2 * EN_LAG; k++) if (r[k] > r[en]) en = k;
  float payda = r[en - 1] - 2 * r[en] + r[en + 1];
  float ince = payda < -1e-6f ? 0.5f * (r[en - 1] - r[en + 1]) / payda : 0.0f;
  if (ince > 0.5f) ince = 0.5f;
  if (ince < -0.5f) ince = -0.5f;
  f[O_GECIKME] = ((float)en - EN_LAG + ince) * CIFT_US;
  f[O_ILINTI_EGIM] = r[EN_LAG + 1] - r[EN_LAG - 1];
  f[O_ILINTI] = r[en];
  #undef SOL
  #undef SAG
}
