/*
  Sese donen kafa - VERI KAYIT yazilimi (Arduino Uno)
  Baglanti: sol KY-038 A0->A1, D0->D3 | sag KY-038 A0->A0, D0->D2 | servo D10 | LED (220 ohm) D6
  ADC: dahili 1.1 V referans, on bolucu 32 -> iki kanal sirayla, kanal basina ~6.15 kHz (her kanal 2 donusum: ilki atilir)
  (bir cift ~163 us: once sol, sonra sag okunur).

  Acilista kafa yumusakca ORTA'ya (90 derece) gelir ve birakilir; kayit boyunca kafa sabit.
  Seri 500000 baud. 'b' -> akis baslar, herhangi bir karakter -> durur.
  'p' -> pot ayari: her 200 ms iki kanalin dc, rms, tepe degeri (metin).
  'r' -> HAM akis: her ornek cifti (bkz. hamAkis).
  Akis IKILI paketlerdir (metin yazdirmak her 10 ms'de ~2.3 ms ornek kaybettiriyordu;
  41 baytlik paket seri tampona sigar, kayip ~0.1 ms). Paket (little endian):
    A5 5A | blok u32 | n u16 | pk0 pk1 i16 | q0 q1 u32 | z0 z1 u16 | on0 on1 i16 |
    tp0 tp1 i16 | d0 d1 u16 | f0 f1 i16 | toplam u8 (A5 5A sonrasi baytlarin toplami)
    0 = sol, 1 = sag
    n   : bloktaki (10 ms) ornek cifti sayisi
    pk  : en buyuk |x - dc|          q : toplam (x - dc)^2   (rms = sqrt(q / n))
    z   : sifir gecisi sayisi (dc etrafinda)
    on  : blok basindan |x - dc| >= ESIK_ON ilk gecis ani, us (iki ornek arasi dogrusal
          aradegerleme; -1: gecmedi)
    tp  : blok basindan en buyuk |x - dc| ani, us (-1: yok)
    d   : bloktaki D0 kenar sayisi   f : blok basindan ilk D0 kenari, us (-1: yok)
  dc her kanal icin bloktan bloga yavas izlenir (KY-038 cikisinin dc'si kayabiliyor).
  LED: herhangi bir kanalda pk >= ESIK_LED olunca 150 ms yanar (kullaniciya "duydum" isareti).
  12 Aralik: sessizlikte pk en fazla 10-17 -> ESIK_ON 25; ikili akista blok basina ~102 cift.
*/
#include <Servo.h>
#include <EEPROM.h>

const uint8_t PIN_SOL = A1, PIN_SAG = A0;
const uint8_t PIN_DSOL = 3, PIN_DSAG = 2;
const uint8_t PIN_SERVO = 10, PIN_LED = 6;
const int ESIK_ON = 25;      // varis ani esigi (sessizlikte pk 10-17)
const int CIFT_US = 163;     // bir ornek ciftinin suresi (olculen: blokta ~61.5 cift, ilk okuma atilinca)
const int ESIK_LED = 60;
const int US_MIN = 400, US_MAX = 2600, US_ORTA = 1472;

Servo servo;
int usSimdi = US_ORTA;

volatile uint16_t kenarSol = 0, kenarSag = 0;
volatile uint32_t ilkSol = 0, ilkSag = 0;   // bloktaki ilk kenar ani (0: yok)
void isrSol() { if (!ilkSol) ilkSol = micros() | 1; kenarSol++; }
void isrSag() { if (!ilkSag) ilkSag = micros() | 1; kenarSag++; }

void ortayaGit() {
  // test_donanim ile ayni konum kaydi (EEPROM 0: 0xA5, 1-2: us)
  if (EEPROM.read(0) == 0xA5) { EEPROM.get(1, usSimdi); usSimdi = constrain(usSimdi, US_MIN, US_MAX); }
  int bas = usSimdi, fark = US_ORTA - bas;
  servo.writeMicroseconds(bas);
  servo.attach(PIN_SERVO, US_MIN, US_MAX);
  servo.writeMicroseconds(bas);
  delay(60);
  uint32_t sure = (uint32_t)abs(fark) / 2; if (sure < 150) sure = 150;
  uint32_t t0 = millis();
  while (millis() - t0 < sure) {
    float k = (1.0 - cos(PI * (float)(millis() - t0) / sure)) / 2.0;
    servo.writeMicroseconds(bas + (int)(fark * k));
    delay(20);
  }
  servo.writeMicroseconds(US_ORTA);
  delay(400);
  servo.detach();
  usSimdi = US_ORTA; EEPROM.update(0, 0xA5); EEPROM.put(1, usSimdi);
}

// Kanal degistirince ADC'nin ornekle-tut kondansatoru onceki kanalin gerilimini tasir
// (on bolucu 32'de ornekleme ~3 us; KY-038 cikis direnci yuksek). 12 Aralik: bir giris
// GND'deyken bile diger kanalin sinyali goruldu. Cozum: kanal degisiminden sonraki ilk
// donusumu at, ikincisini kullan.
static inline int oku(uint8_t pin) { analogRead(pin); return analogRead(pin); }

struct __attribute__((packed)) Paket {
  uint8_t s1, s2;
  uint32_t blok; uint16_t n;
  int16_t pk0, pk1; uint32_t q0, q1; uint16_t z0, z1;
  int16_t on0, on1, tp0, tp1;
  uint16_t d0, d1; int16_t f0, f1;
  uint8_t toplam;
};

// esik gecisinin blok basina gore ani: onceki ornek |onceki|, simdiki |simdi|, cift ani t
static inline int16_t gecisAni(uint32_t t, int onceki, int simdi) {
  long geri = (long)(simdi - ESIK_ON) * CIFT_US / (simdi - onceki > 0 ? simdi - onceki : 1);
  if (geri > CIFT_US) geri = CIFT_US;
  long v = (long)t - geri;
  return v < 0 ? 0 : (int16_t)v;
}

void akis() {
  // dc baslangici: 100 ms ortalama (x16 sabit nokta)
  int32_t s0 = 0, s1 = 0; uint16_t n0 = 0;
  uint32_t t0 = micros();
  while (micros() - t0 < 100000UL) { s0 += oku(PIN_SOL); s1 += oku(PIN_SAG); n0++; }
  int32_t dc0 = s0 * 16 / n0, dc1 = s1 * 16 / n0;
  noInterrupts(); kenarSol = kenarSag = 0; ilkSol = ilkSag = 0; interrupts();
  uint16_t onceSol = 0, onceSag = 0;
  uint32_t ledKapat = 0;
  Paket pk;
  pk.s1 = 0xA5; pk.s2 = 0x5A;
  uint32_t bas = micros();
  for (uint32_t blok = 0; !Serial.available(); blok++) {
    uint32_t bBas = bas + blok * 10000UL, bitis = bBas + 10000UL;
    int o0 = dc0 >> 4, o1 = dc1 >> 4;
    int pk0 = 0, pk1 = 0; uint32_t q0 = 0, q1 = 0; int32_t t0s = 0, t1s = 0;
    uint16_t z0 = 0, z1 = 0, k = 0;
    int16_t on0 = -1, on1 = -1, tp0 = -1, tp1 = -1;
    int onc0 = 0, onc1 = 0;
    bool p0 = false, p1 = false;
    while ((int32_t)(micros() - bitis) < 0) {
      int ha = oku(PIN_SOL), hb = oku(PIN_SAG);
      uint32_t t = micros() - bBas;
      int a = ha - o0, b = hb - o1;
      t0s += ha; t1s += hb;
      int ma = abs(a), mb = abs(b);
      if (ma > pk0) { pk0 = ma; tp0 = t; }
      if (mb > pk1) { pk1 = mb; tp1 = t; }
      if (on0 < 0 && ma >= ESIK_ON) on0 = gecisAni(t, onc0, ma);
      if (on1 < 0 && mb >= ESIK_ON) on1 = gecisAni(t, onc1, mb);
      onc0 = ma; onc1 = mb;
      q0 += (int32_t)a * a; q1 += (int32_t)b * b;
      bool y0 = a > 0, y1 = b > 0;
      if (k) { if (y0 != p0) z0++; if (y1 != p1) z1++; }
      p0 = y0; p1 = y1; k++;
    }
    noInterrupts();
    uint16_t ks = kenarSol, kg = kenarSag; uint32_t i0 = ilkSol, i1 = ilkSag; ilkSol = ilkSag = 0;
    interrupts();
    if (k) { dc0 += (t0s * 16 / k - dc0) / 16; dc1 += (t1s * 16 / k - dc1) / 16; }
    if (pk0 >= ESIK_LED || pk1 >= ESIK_LED) { digitalWrite(PIN_LED, HIGH); ledKapat = millis() + 150; }
    else if (ledKapat && (int32_t)(millis() - ledKapat) >= 0) { digitalWrite(PIN_LED, LOW); ledKapat = 0; }
    pk.blok = blok; pk.n = k;
    pk.pk0 = pk0; pk.pk1 = pk1; pk.q0 = q0; pk.q1 = q1; pk.z0 = z0; pk.z1 = z1;
    pk.on0 = on0; pk.on1 = on1; pk.tp0 = tp0; pk.tp1 = tp1;
    pk.d0 = ks - onceSol; pk.d1 = kg - onceSag;
    pk.f0 = i0 ? (int16_t)(i0 - bBas) : -1; pk.f1 = i1 ? (int16_t)(i1 - bBas) : -1;
    uint8_t cs = 0; const uint8_t* b = (const uint8_t*)&pk;
    for (uint8_t i = 2; i < sizeof(Paket) - 1; i++) cs += b[i];
    pk.toplam = cs;
    Serial.write(b, sizeof(Paket));
    onceSol = ks; onceSag = kg;
  }
  while (Serial.available()) Serial.read();
  digitalWrite(PIN_LED, LOW);
  Serial.println(F("#DUR"));
}

// p: pot ayari icin canli olcum; her 200 ms: ham ortalama (dc), rms ve tepe (dc'ye gore), iki kanal.
// Herhangi bir karakter gelince durur. 12 Aralik: potlar A0'in dc'sini ve kazancini degistiriyor.
void potAyar() {
  int o0 = oku(PIN_SOL), o1 = oku(PIN_SAG);
  while (!Serial.available()) {
    int32_t s0 = 0, s1 = 0; uint32_t q0 = 0, q1 = 0; int pk0 = 0, pk1 = 0; uint16_t k = 0;
    uint32_t t0 = millis();
    while (millis() - t0 < 200) {
      int ha = oku(PIN_SOL), hb = oku(PIN_SAG);
      int a = ha - o0, b = hb - o1;
      s0 += ha; s1 += hb; q0 += (int32_t)a * a; q1 += (int32_t)b * b;
      if (abs(a) > pk0) pk0 = abs(a); if (abs(b) > pk1) pk1 = abs(b);
      k++;
    }
    o0 = s0 / k; o1 = s1 / k;
    Serial.print(F("P,")); Serial.print(o0); Serial.print(','); Serial.print(o1); Serial.print(',');
    Serial.print(sqrt((float)q0 / k), 2); Serial.print(','); Serial.print(sqrt((float)q1 / k), 2); Serial.print(',');
    Serial.print(pk0); Serial.print(','); Serial.println(pk1);
  }
  while (Serial.available()) Serial.read();
  Serial.println(F("#DUR"));
}

// r: HAM akis. Her ornek cifti (sol, sag; 10 bit, u16 little endian, 4 bayt) okunur okunmaz
// gonderilir; her 64 ciftin basinda baslik: A5 5A | cerceve no u16 | micros u32.
// (Veri baytlarinda A5 5A dizisi olusamaz: 10 bitlik orneklerin yuksek bayti <= 3.)
// ~6.1k cift/s x 4 bayt ~ 25 kB/s; 500000 baud ~ 50 kB/s tasir. Herhangi bir karakter -> dur.
// 12 Aralik: seviye farki uzakta kayboluyor; yonu varis zamani farkindan (capraz ilinti)
// bulmak icin ham sinyal gerekli.
void hamAkis() {
  uint16_t cerceve = 0;
  digitalWrite(PIN_LED, HIGH);
  while (!Serial.available()) {
    uint32_t t = micros();
    uint8_t h[8] = {0xA5, 0x5A, (uint8_t)cerceve, (uint8_t)(cerceve >> 8),
                    (uint8_t)t, (uint8_t)(t >> 8), (uint8_t)(t >> 16), (uint8_t)(t >> 24)};
    Serial.write(h, 8);
    for (uint8_t i = 0; i < 64; i++) {
      uint16_t a = oku(PIN_SOL), b = oku(PIN_SAG);
      uint8_t v[4] = {(uint8_t)a, (uint8_t)(a >> 8), (uint8_t)b, (uint8_t)(b >> 8)};
      Serial.write(v, 4);
    }
    cerceve++;
  }
  while (Serial.available()) Serial.read();
  digitalWrite(PIN_LED, LOW);
  Serial.println();
  Serial.println(F("#DUR"));
}

void setup() {
  Serial.begin(500000);
  pinMode(PIN_LED, OUTPUT);
  pinMode(PIN_DSOL, INPUT); pinMode(PIN_DSAG, INPUT);
  attachInterrupt(digitalPinToInterrupt(PIN_DSOL), isrSol, CHANGE);
  attachInterrupt(digitalPinToInterrupt(PIN_DSAG), isrSag, CHANGE);
  ADCSRA = (ADCSRA & 0xF8) | 0x05;           // on bolucu 32
  analogReference(INTERNAL);
  for (uint8_t i = 0; i < 50; i++) { analogRead(PIN_SOL); delay(2); }
  ortayaGit();
  Serial.println(F("#HAZIR kafa=ORTA"));
}

void loop() {
  if (!Serial.available()) return;
  char c = Serial.read();
  if (c == 'b') akis();
  else if (c == 'p') potAyar();
  else if (c == 'r') hamAkis();
}
