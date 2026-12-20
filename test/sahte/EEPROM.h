#pragma once
#include <cstring>
struct EepromSahte { uint8_t b[64]; EepromSahte() { memset(b, 255, 64); }
  uint8_t read(int a) { return b[a]; } void update(int a, uint8_t v) { b[a] = v; }
  template <class T> void put(int a, T v) { memcpy(b + a, &v, 2); }
  template <class T> void get(int a, T &v) { int16_t t; memcpy(&t, b + a, 2); v = t; } };
static EepromSahte EEPROM;
