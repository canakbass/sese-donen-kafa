// En sade servo testi (Arduino "Sweep" ornegi ile ayni mantik). Baska hicbir sey yok.
// Servo turuncu -> D10, kirmizi -> 5V, kahverengi -> GND (DOGRUDAN Arduino'ya)
#include <Servo.h>
Servo s;
void setup() { s.attach(10); }
void loop() {
  for (int a = 0; a <= 180; a++) { s.write(a); delay(15); }
  delay(500);
  for (int a = 180; a >= 0; a--) { s.write(a); delay(15); }
  delay(500);
}
