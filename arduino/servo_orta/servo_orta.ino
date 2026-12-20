/*
  Servoyu tam ortaya (90 derece = 1472 us, Servo kutuphanesi varsayilani) getirir ve TUTAR.
  Kafayi servo kolu uzerinde duzlemek (masaya dik/paralel takmak) icin. LED yanik = tutuyor.
*/
#include <Servo.h>
Servo s;
void setup() {
  pinMode(6, OUTPUT);
  s.write(90);          // baglanmadan once: ilk darbe dogrudan 90
  s.attach(10);
  s.write(90);
  digitalWrite(6, HIGH);
}
void loop() {}
