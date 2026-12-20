/*
  Sade yumusak hareket denemesi: hazir ServoEasing kutuphanesi (ArminJo) ile.
  Baska hicbir is yapmaz (ADC yok, seri komut yok). Amac: titreme koddan mi donanimdan mi?
  Dongu: 4 hizda (LED 1..4 kez yanip soner) ORTA -> SOL -> ORTA -> SAG -> ORTA.
  12 Aralik bulgusu: yavas harekette agir kafa disli boslugunda salliyor. Servo sinyali D10.
*/
#include <ServoEasing.hpp>

const uint8_t PIN_SERVO = 10;
const uint8_t PIN_LED = 6;
const uint16_t HIZLAR[] = {60, 120, 200, 350};   // derece / saniye; LED 1..4 kez yanip soner

ServoEasing kafa;
uint16_t hiz = 60;

void git(int aci) {
  kafa.easeTo(aci, hiz);        // bitene kadar bekler
  delay(1200);
}

void setup() {
  pinMode(PIN_LED, OUTPUT);
  kafa.attach(PIN_SERVO, 90);   // 90'dan basla
  kafa.setEasingType(EASE_QUADRATIC_IN_OUT);
  delay(1000);
}

void loop() {
  for (uint8_t h = 0; h < 4; h++) {
    for (uint8_t i = 0; i <= h; i++) { digitalWrite(PIN_LED, HIGH); delay(250); digitalWrite(PIN_LED, LOW); delay(250); }
    delay(500);
    hiz = HIZLAR[h];
    git(0); git(90); git(180); git(90);
  }
  delay(2000);
}
