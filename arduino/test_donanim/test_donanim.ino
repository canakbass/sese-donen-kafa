/*
  Sese donen kafa - donanim testi
  Baglanti: sol KY-038 A0->A1, D0->D3 | sag KY-038 A0->A0, D0->D2
            servo sinyal->D10 | LED (220 ohm) -> D6
  Seri: 500000 baud. Komutlar:
    g          : 1 s sessizlik istatistigi (ortalama, min, max, std, ornekleme hizi)
    k          : 3 s kayit; 10 ms bloklar halinde tepe-tepe, RMS, sifir gecisi, D0 kenarlari
    sNNN       : servoyu NNN dereceye goturur (or. s90), sonra birakir
    l1 / l0    : LED ac / kapat
    yNNN       : kafayi NNN dereceye yumusak goturur (kalibre US_SOL..US_SAG), varinca birakir
    uNNNN      : kafayi NNNN us darbe genisligine yumusak goturur (kalibrasyon icin)
    e          : baslangic ayari: once tam sol, sonra orta
    nNNNN      : kafayi HAREKET ETTIRMEDEN bilinen konumu NNNN us olarak kaydet
    zT         : 3 s ham ornek akisi, tek kanal (T: 1 sol, 2 sag), ikili
    aNN,T      : dinle; ses (tepe-tepe >= NN) ya da D0 gelince LED yanar (T: 0 ikisi, 1 sol, 2 sag)
*/
#include <Servo.h>
#include <EEPROM.h>

// Fiziksel baglanti: sol modul A1/D3, sag modul A0/D2 (12 Aralik'ta kurulumda boyle yapildi)
const uint8_t PIN_SOL = A1, PIN_SAG = A0;
const uint8_t PIN_DSOL = 3, PIN_DSAG = 2;
const uint8_t PIN_SERVO = 10, PIN_LED = 6;  // 12 Aralik: D9 yerine D10 denendi

Servo servo;

// Kafanin konumu mikrosaniye (darbe genisligi) olarak tutulur. Seri port her acildiginda
// Uno yeniden basladigi icin EEPROM'da saklanir (0: isaret 0xA5, 1-2: us).
// Kalibrasyon: US_SOL = kafa tam solda, US_SAG = tam sagda (12 Aralik: varsayilan, olculecek)
const int US_MIN = 400, US_MAX = 2600;      // izin verilen mutlak sinir
int US_SOL = 544, US_SAG = 2400;
int usSimdi = 1472;
int aciUs(int aci) { return map(constrain(aci, 0, 180), 0, 180, US_SOL, US_SAG); }
void konumKaydet(int us) { usSimdi = us; EEPROM.update(0, 0xA5); EEPROM.put(1, us); }

long vccOku();
void referansOtur() { for (uint8_t i = 0; i < 50; i++) { analogRead(PIN_SOL); delay(2); } }

// Yumusak hareket: kosinus profili (yavas basla, hizlan, yavas dur), her servo karesinde (20 ms)
// bir guncelleme. Sure mesafeyle orantili: 0.5 ms / us (~200 derece/s, 90 derece ~ 0.46 s).
// 12 Aralik: yavas harekette (60 derece/s) agir kafa disli boslugunda salliyordu. Varinca birakir.
void yavasGitUs(int hedef) {
  hedef = constrain(hedef, US_MIN, US_MAX);
  int bas = usSimdi, fark = hedef - bas;
  servo.writeMicroseconds(bas);
  if (!servo.attached()) servo.attach(PIN_SERVO, US_MIN, US_MAX);
  servo.writeMicroseconds(bas);           // ilk darbe bilinen konumda olsun (sicrama yok)
  delay(60);
  uint32_t sure = (uint32_t)abs(fark) / 2; if (sure < 150) sure = 150;   // ~200 derece/s
  long vmin = 99999;
  uint32_t t0 = millis(), son = 0;
  while (true) {
    uint32_t t = millis() - t0;
    if (t >= sure) break;
    if (t - son >= 20 || son == 0) {
      float k = (1.0 - cos(PI * (float)t / sure)) / 2.0;
      servo.writeMicroseconds(bas + (int)(fark * k));
      son = t ? t : 1;
    }
    long v = vccOku(); if (v < vmin) vmin = v;
  }
  servo.writeMicroseconds(hedef);
  uint32_t b = millis();
  while (millis() - b < 400) { long v = vccOku(); if (v < vmin) vmin = v; }
  servo.detach();
  konumKaydet(hedef);
  referansOtur();                          // vccOku referansi degistirdi; 1.1 V'a geri otursun
  Serial.print(F("#KAFA us=")); Serial.print(hedef);
  Serial.print(F(" sure_ms=")); Serial.print(millis() - t0);
  Serial.print(F(" vcc_min_mV=")); Serial.println(vmin);
}

// e: baslangic ayari - once tam sola, sonra ortaya
void evlen() {
  yavasGitUs(US_SOL);
  delay(300);
  yavasGitUs(aciUs(90));
}

volatile uint16_t kenarSol = 0, kenarSag = 0;
volatile uint32_t ilkSol = 0, ilkSag = 0;
void isrSol() { if (kenarSol == 0) ilkSol = micros(); kenarSol++; }
void isrSag() { if (kenarSag == 0) ilkSag = micros(); kenarSag++; }

// ADC on bolucu 32 -> ~38 kHz donusum (iki kanal sirayla ~19 kHz/kanal)
void hizliAdc() {
  ADCSRA = (ADCSRA & 0xF8) | 0x05;
}

void sessizlik() {
  const uint32_t SURE = 1000000UL;
  uint32_t n = 0;
  int32_t s0 = 0, s1 = 0;
  uint64_t q0 = 0, q1 = 0;
  int mn0 = 1023, mx0 = 0, mn1 = 1023, mx1 = 0;
  uint32_t t0 = micros();
  while (micros() - t0 < SURE) {
    int a = analogRead(PIN_SOL);
    int b = analogRead(PIN_SAG);
    s0 += a; s1 += b; q0 += (uint32_t)a * a; q1 += (uint32_t)b * b;
    if (a < mn0) mn0 = a; if (a > mx0) mx0 = a;
    if (b < mn1) mn1 = b; if (b > mx1) mx1 = b;
    n++;
  }
  float m0 = (float)s0 / n, m1 = (float)s1 / n;
  float sd0 = sqrt((float)q0 / n - m0 * m0), sd1 = sqrt((float)q1 / n - m1 * m1);
  Serial.print(F("#ORNEK_HIZI_KANAL=")); Serial.println(n);
  Serial.print(F("#SOL ort=")); Serial.print(m0, 2); Serial.print(F(" min=")); Serial.print(mn0);
  Serial.print(F(" max=")); Serial.print(mx0); Serial.print(F(" std=")); Serial.println(sd0, 3);
  Serial.print(F("#SAG ort=")); Serial.print(m1, 2); Serial.print(F(" min=")); Serial.print(mn1);
  Serial.print(F(" max=")); Serial.print(mx1); Serial.print(F(" std=")); Serial.println(sd1, 3);
  Serial.print(F("#D0 sol=")); Serial.print(digitalRead(PIN_DSOL));
  Serial.print(F(" sag=")); Serial.println(digitalRead(PIN_DSAG));
}

void kayit() {
  // once 100 ms ortalama (sifir gecisi icin orta seviye)
  int32_t s0 = 0, s1 = 0; uint16_t n = 0;
  uint32_t t0 = micros();
  while (micros() - t0 < 100000UL) { s0 += analogRead(PIN_SOL); s1 += analogRead(PIN_SAG); n++; }
  int ort0 = s0 / n, ort1 = s1 / n;
  Serial.print(F("#ORT sol=")); Serial.print(ort0); Serial.print(F(" sag=")); Serial.println(ort1);
  Serial.println(F("#COLS=t_ms,n,ppSol,ppSag,rmsSol,rmsSag,zcSol,zcSag,dSol,dSag"));
  noInterrupts(); kenarSol = kenarSag = 0; ilkSol = ilkSag = 0; interrupts();
  uint16_t onceSol = 0, onceSag = 0;
  digitalWrite(PIN_LED, HIGH);  // kayit suruyor isareti
  uint32_t bas = micros();
  for (uint16_t blok = 0; blok < 600; blok++) {
    uint32_t bitis = bas + (uint32_t)(blok + 1) * 10000UL;
    int mn0 = 1023, mx0 = 0, mn1 = 1023, mx1 = 0;
    uint32_t q0 = 0, q1 = 0; uint16_t z0 = 0, z1 = 0, k = 0;
    bool p0 = false, p1 = false, ilk = true;
    while ((int32_t)(micros() - bitis) < 0) {
      int a = analogRead(PIN_SOL) - ort0;
      int b = analogRead(PIN_SAG) - ort1;
      if (a < mn0) mn0 = a; if (a > mx0) mx0 = a;
      if (b < mn1) mn1 = b; if (b > mx1) mx1 = b;
      q0 += (int32_t)a * a; q1 += (int32_t)b * b;
      bool y0 = a > 0, y1 = b > 0;
      if (!ilk) { if (y0 != p0) z0++; if (y1 != p1) z1++; }
      p0 = y0; p1 = y1; ilk = false; k++;
    }
    noInterrupts(); uint16_t ks = kenarSol, kg = kenarSag; interrupts();
    Serial.print(blok * 10); Serial.print(',');
    Serial.print(k); Serial.print(',');
    Serial.print(mx0 - mn0); Serial.print(',');
    Serial.print(mx1 - mn1); Serial.print(',');
    Serial.print(sqrt((float)q0 / k), 1); Serial.print(',');
    Serial.print(sqrt((float)q1 / k), 1); Serial.print(',');
    Serial.print(z0); Serial.print(',');
    Serial.print(z1); Serial.print(',');
    Serial.print(ks - onceSol); Serial.print(',');
    Serial.println(kg - onceSag);
    onceSol = ks; onceSag = kg;
  }
  digitalWrite(PIN_LED, LOW);
  Serial.print(F("#ILK_KENAR_US sol=")); Serial.print(ilkSol ? (long)(ilkSol - bas) : -1L);
  Serial.print(F(" sag=")); Serial.println(ilkSag ? (long)(ilkSag - bas) : -1L);
}

// m: 60 s boyunca her 250 ms'de iki kanalin ortalamasini ve D0 durumunu yazar
// (vida ayari icin; herhangi bir karakter gelirse durur)
void izle() {
  uint32_t t0 = millis();
  while (millis() - t0 < 60000UL && !Serial.available()) {
    int32_t s0 = 0, s1 = 0; uint16_t n = 0;
    uint32_t b = millis();
    while (millis() - b < 250) { s0 += analogRead(PIN_SOL); s1 += analogRead(PIN_SAG); n++; }
    Serial.print(F("SOL=")); Serial.print(s0 / n);
    Serial.print(F("  SAG=")); Serial.print(s1 / n);
    Serial.print(F("   D0 sol=")); Serial.print(digitalRead(PIN_DSOL));
    Serial.print(F(" sag=")); Serial.println(digitalRead(PIN_DSAG));
  }
}

// Besleme gerilimi (mV): dahili 1.1 V referansi AVcc'ye gore olculur
long vccOku() {
  ADMUX = _BV(REFS0) | 0x0E;
  delayMicroseconds(400);
  ADCSRA |= _BV(ADSC);
  while (ADCSRA & _BV(ADSC)) {}
  uint16_t r = ADC;
  return r ? 1125300L / r : 0;  // 1.1 * 1023 * 1000
}

// hNNN: servoyu NNN dereceye goturur ve BIRAKMAZ; 1.5 s boyunca en dusuk Vcc'yi yazar
void tut(int aci) {
  if (!servo.attached()) servo.attach(PIN_SERVO);
  digitalWrite(PIN_LED, HIGH);
  servo.write(aci); konumKaydet(servo.readMicroseconds());
  long vmin = 99999, vtop = 0, vson = 0; uint16_t vn = 0, vsn = 0;
  uint32_t t0 = millis();
  while (millis() - t0 < 1500) {
    long v = vccOku(); if (v < vmin) vmin = v;
    vtop += v; vn++;
    if (millis() - t0 > 1000) { vson += v; vsn++; }   // son 0.5 s: servo durmus olmali
    if (millis() - t0 > 150) digitalWrite(PIN_LED, LOW);
  }
  Serial.print(F("#TUT aci=")); Serial.print(aci);
  Serial.print(F(" vcc_min_mV=")); Serial.print(vmin);
  Serial.print(F(" vcc_ort_mV=")); Serial.print(vtop / vn);
  Serial.print(F(" vcc_son05s_mV=")); Serial.println(vsn ? vson / vsn : 0);
}

// pNNN: servoyu NNN dereceye ayarlar, D9'daki darbeleri 300 ms boyunca dogrudan
// pin kaydindan (PINB bit1) olcer: darbe sayisi ve ortalama genislik (us)
void darbeOlc(int aci) {
  if (!servo.attached()) servo.attach(PIN_SERVO);
  servo.write(aci); konumKaydet(servo.readMicroseconds());
  delay(50);
  uint16_t sayi = 0; uint32_t toplam = 0, enKisa = 99999, enUzun = 0;
  bool once = PINB & _BV(2);  // D10 = PB2
  uint32_t yukselis = 0, t0 = micros();
  while (micros() - t0 < 300000UL) {
    bool simdi = PINB & _BV(2);
    if (simdi && !once) yukselis = micros();
    if (!simdi && once && yukselis) {
      uint32_t g = micros() - yukselis;
      sayi++; toplam += g; if (g < enKisa) enKisa = g; if (g > enUzun) enUzun = g;
    }
    once = simdi;
  }
  Serial.print(F("#DARBE aci=")); Serial.print(aci);
  Serial.print(F(" sayi=")); Serial.print(sayi);
  Serial.print(F(" ort_us=")); Serial.print(sayi ? toplam / sayi : 0);
  Serial.print(F(" min_us=")); Serial.print(sayi ? enKisa : 0);
  Serial.print(F(" max_us=")); Serial.print(enUzun);
  Serial.print(F(" attached=")); Serial.println(servo.attached());
}

// aNN: surekli dinler; herhangi bir mikrofonda 20 ms'lik tepe-tepe >= NN (varsayilan 60)
// ya da bir D0 kenari gorulurse LED'i yakar. Ses bitince (200 ms sessizlik) olayin ozetini yazar.
// Herhangi bir karakter gelince ya da 5 dk sonra durur.
// taraf: 0 = ikisi, 1 = yalniz sol, 2 = yalniz sag (tek tarafta her 100 ms canli cubuk da yazar)
void dinle(int esik, int taraf) {
  if (esik <= 0) esik = 60;
  Serial.print(F("#DINLE esik_pp=")); Serial.print(esik);
  Serial.print(F(" taraf=")); Serial.println(taraf == 1 ? F("SOL") : taraf == 2 ? F("SAG") : F("IKISI"));
  int cubukPp = 0; uint16_t cubukD = 0; uint8_t cubukN = 0;
  delay(20); while (Serial.available()) Serial.read();  // komuttan kalan "\n" durdurmasin
  noInterrupts(); kenarSol = kenarSag = 0; interrupts();
  uint16_t onceSol = 0, onceSag = 0, no = 0;
  bool olayVar = false;
  uint32_t olayBas = 0, sonSes = 0, t0 = millis();
  int tepeSol = 0, tepeSag = 0; uint16_t dSol = 0, dSag = 0;
  while (millis() - t0 < 300000UL && !Serial.available()) {
    int mn0 = 1023, mx0 = 0, mn1 = 1023, mx1 = 0;
    uint32_t b = millis();
    while (millis() - b < 20) {
      int a = analogRead(PIN_SOL), c = analogRead(PIN_SAG);
      if (a < mn0) mn0 = a; if (a > mx0) mx0 = a;
      if (c < mn1) mn1 = c; if (c > mx1) mx1 = c;
    }
    noInterrupts(); uint16_t ks = kenarSol, kg = kenarSag; interrupts();
    int pp0 = mx0 - mn0, pp1 = mx1 - mn1;
    uint16_t d0 = ks - onceSol, d1 = kg - onceSag; onceSol = ks; onceSag = kg;
    bool sesSol = pp0 >= esik || d0, sesSag = pp1 >= esik || d1;
    bool ses = taraf == 1 ? sesSol : taraf == 2 ? sesSag : (sesSol || sesSag);
    if (taraf) {
      int pp = taraf == 1 ? pp0 : pp1;
      if (pp > cubukPp) cubukPp = pp;
      cubukD += taraf == 1 ? d0 : d1;
      if (++cubukN == 5) {   // 100 ms
        Serial.print(taraf == 1 ? F("SOL pp=") : F("SAG pp="));
        if (cubukPp < 100) Serial.print(' '); if (cubukPp < 10) Serial.print(' ');
        Serial.print(cubukPp); Serial.print(F(" |"));
        int u = cubukPp / 10; if (u > 40) u = 40;
        for (int i = 0; i < 40; i++) Serial.print(i < u ? '#' : (i == esik / 10 ? ':' : ' '));
        Serial.print(F("| D0=")); Serial.print(digitalRead(taraf == 1 ? PIN_DSOL : PIN_DSAG));
        Serial.print(F(" kenar=")); Serial.println(cubukD);
        cubukPp = 0; cubukD = 0; cubukN = 0;
      }
    }
    uint32_t simdi = millis();
    if (ses) {
      if (!olayVar) { olayVar = true; olayBas = b; tepeSol = tepeSag = 0; dSol = dSag = 0; }
      digitalWrite(PIN_LED, HIGH);
      sonSes = simdi;
      if (pp0 > tepeSol) tepeSol = pp0; if (pp1 > tepeSag) tepeSag = pp1;
      dSol += d0; dSag += d1;
    } else if (olayVar && simdi - sonSes >= 200) {
      digitalWrite(PIN_LED, LOW);
      olayVar = false;
      const __FlashStringHelper* yon = F("ORTA");
      if (tepeSol > tepeSag * 1.2) yon = F("SOL guclu");
      else if (tepeSag > tepeSol * 1.2) yon = F("SAG guclu");
      Serial.print(F("SES #")); Serial.print(++no);
      Serial.print(F("  sure_ms=")); Serial.print(sonSes - olayBas + 20);
      Serial.print(F("  ppSol=")); Serial.print(tepeSol);
      Serial.print(F("  ppSag=")); Serial.print(tepeSag);
      Serial.print(F("  D0sol=")); Serial.print(dSol);
      Serial.print(F("  D0sag=")); Serial.print(dSag);
      Serial.print(F("  -> ")); Serial.println(yon);
    }
  }
  digitalWrite(PIN_LED, LOW);
  while (Serial.available()) Serial.read();
  Serial.println(F("#DINLE=bitti"));
}

// zT: tek kanal ham ornek akisi (T: 1 sol, 2 sag). 3 s, 80 us aralik (12.5 kHz),
// her ornek 2 bayt (little endian). Kayit boyunca LED yanar.
void hamAkis(int taraf) {
  const uint16_t N = 37500; const uint16_t DT = 80;
  uint8_t pin = taraf == 2 ? PIN_SAG : PIN_SOL;
  Serial.print(F("#HAM n=")); Serial.print(N); Serial.print(F(" dt_us=")); Serial.print(DT);
  Serial.print(F(" taraf=")); Serial.println(taraf == 2 ? F("SAG") : F("SOL"));
  Serial.flush();
  digitalWrite(PIN_LED, HIGH);
  uint32_t hedef = micros();
  for (uint16_t i = 0; i < N; i++) {
    hedef += DT;
    int v = analogRead(pin);
    Serial.write((uint8_t)(v & 0xFF)); Serial.write((uint8_t)(v >> 8));
    while ((int32_t)(micros() - hedef) < 0) {}
  }
  Serial.flush();
  digitalWrite(PIN_LED, LOW);
  Serial.println();
}

void setup() {
  Serial.begin(500000);
  pinMode(PIN_LED, OUTPUT);
  pinMode(PIN_DSOL, INPUT);
  pinMode(PIN_DSAG, INPUT);
  attachInterrupt(digitalPinToInterrupt(PIN_DSOL), isrSol, CHANGE);
  attachInterrupt(digitalPinToInterrupt(PIN_DSAG), isrSag, CHANGE);
  hizliAdc();
  analogReference(INTERNAL);  // 1.1 V artik varsayilan (KY-038 sinyali kucuk)
  for (uint8_t i = 0; i < 50; i++) { analogRead(PIN_SOL); delay(2); }
  if (EEPROM.read(0) == 0xA5) { EEPROM.get(1, usSimdi); usSimdi = constrain(usSimdi, US_MIN, US_MAX); }
  Serial.print(F("#HAZIR us=")); Serial.println(usSimdi);
}

void loop() {
  if (!Serial.available()) return;
  char c = Serial.read();
  if (c == 'g') { sessizlik(); Serial.println(F("#END")); }
  else if (c == 'k') { kayit(); Serial.println(F("#END")); }
  else if (c == 'm') { izle(); Serial.println(F("#END")); }
  else if (c == 'z') { int t = Serial.parseInt(); hamAkis(t); Serial.println(F("#END")); }
  else if (c == 'a') { int e = Serial.parseInt(); int t = Serial.parseInt(); dinle(e, t); Serial.println(F("#END")); }
  else if (c == 'h') {
    int aci = Serial.parseInt();          // ONCE degiskene: constrain() makrosu argumani
    tut(constrain(aci, 0, 180));          // birden fazla kez calistirir (parseInt -> 0)
    Serial.println(F("#END"));
  }
  else if (c == 'w') {
    // surekli uctan uca: 0 -> 180 -> 0 ... herhangi bir karakter gelene kadar
    servo.attach(PIN_SERVO);
    bool dur = false; uint16_t tur = 0;
    while (!dur) {
      for (int a = 0; a <= 180 && !dur; a++) { servo.write(a); delay(12); dur = Serial.available(); }
      if (!dur) { delay(400); Serial.print(F("uc=180 tur=")); Serial.println(++tur); }
      for (int a = 180; a >= 0 && !dur; a--) { servo.write(a); delay(12); dur = Serial.available(); }
      if (!dur) { delay(400); Serial.print(F("uc=0   tur=")); Serial.println(tur); }
    }
    while (Serial.available()) Serial.read();
    servo.write(90); delay(500); servo.detach(); konumKaydet(servo.readMicroseconds());
    Serial.println(F("#SERVO=durdu_ortada")); Serial.println(F("#END"));
  }
  else if (c == 'p') {
    int aci = Serial.parseInt();
    darbeOlc(constrain(aci, 0, 180));
    Serial.println(F("#END"));
  }
  else if (c == 'y') { int a = Serial.parseInt(); yavasGitUs(aciUs(a)); Serial.println(F("#END")); }
  else if (c == 'u') { int u = Serial.parseInt(); yavasGitUs(u); Serial.println(F("#END")); }
  else if (c == 'e') { evlen(); Serial.println(F("#END")); }
  else if (c == 'n') { int u = Serial.parseInt(); konumKaydet(constrain(u, US_MIN, US_MAX)); Serial.print(F("#KONUM us=")); Serial.println(usSimdi); Serial.println(F("#END")); }
  else if (c == 'x') { servo.detach(); Serial.println(F("#SERVO=birakildi")); Serial.println(F("#END")); }
  else if (c == 'v') { Serial.print(F("#VCC_mV=")); Serial.println(vccOku()); Serial.println(F("#END")); }
  else if (c == 't') {
    // gorsel test: LED 3 kez yanip soner, sonra servo yavasca 0 -> 180 -> 90 (bagli kalir)
    for (uint8_t i = 0; i < 3; i++) { digitalWrite(PIN_LED, HIGH); delay(300); digitalWrite(PIN_LED, LOW); delay(300); }
    servo.attach(PIN_SERVO);
    for (int a = 90; a >= 0; a -= 2) { servo.write(a); delay(20); }
    delay(500);
    for (int a = 0; a <= 180; a += 2) { servo.write(a); delay(20); }
    delay(500);
    for (int a = 180; a >= 90; a -= 2) { servo.write(a); delay(20); }
    delay(800);
    servo.detach(); konumKaydet(servo.readMicroseconds());
    Serial.println(F("#SERVO_TEST=bitti")); Serial.println(F("#END"));
  }
  else if (c == 's') {
    int aci = Serial.parseInt();
    aci = constrain(aci, 0, 180);
    servo.attach(PIN_SERVO); servo.write(aci); delay(600); servo.detach(); konumKaydet(servo.readMicroseconds());
    Serial.print(F("#SERVO=")); Serial.println(aci); Serial.println(F("#END"));
  }
  else if (c == 'l') {
    while (!Serial.available()) {}
    char d = Serial.read();
    digitalWrite(PIN_LED, d == '1' ? HIGH : LOW);
    Serial.print(F("#LED=")); Serial.println(d); Serial.println(F("#END"));
  }
  else if (c == 'r') {
    // r1: dahili 1.1 V referans (~4.5 kat ince cozunurluk), r5: varsayilan 5 V
    while (!Serial.available()) {}
    char d = Serial.read();
    analogReference(d == '1' ? INTERNAL : DEFAULT);
    for (uint8_t i = 0; i < 50; i++) { analogRead(PIN_SOL); delay(2); }  // referans otursun
    Serial.print(F("#REF=")); Serial.println(d == '1' ? F("1.1V") : F("5V"));
    Serial.println(F("#END"));
  }
}
