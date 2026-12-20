// Sadece A0 ve A1'deki voltaji gosterir. Baska bir sey yapmaz.
void setup() {
  Serial.begin(115200);
}

void loop() {
  float a0 = analogRead(A0) * 5.0 / 1023.0;
  float a1 = analogRead(A1) * 5.0 / 1023.0;
  Serial.print("A0 (sag): ");
  Serial.print(a0, 3);
  Serial.print(" V     A1 (sol): ");
  Serial.print(a1, 3);
  Serial.println(" V");
  delay(200);
}
