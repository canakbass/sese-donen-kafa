// Kartsiz deneme icin sahte Arduino katmani: zaman sanal, ses sentetik, seri port stdin/stdout.
#pragma once
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <algorithm>
#include <string>
#define F(x) x
#define PROGMEM
#define pgm_read_float(p) (*(p))
#define HIGH 1
#define LOW 0
#define OUTPUT 1
#define PI 3.14159265358979
using std::max; using std::min;
#define constrain(x,a,b) ((x)<(a)?(a):((x)>(b)?(b):(x)))
typedef uint8_t byte;
extern uint64_t simUs; extern int simServo, simLed;
void simIlerle(uint64_t us);
inline uint32_t millis() { return simUs / 1000; }
inline uint32_t micros() { return simUs; }
inline void delay(uint32_t ms) { simIlerle(ms * 1000ULL); }
inline void pinMode(int, int) {}
inline void digitalWrite(int, int v) { simLed = v; }
struct SeriSahte {
  int tampon[64]; int bas = 0, n = 0;                 // gercek kart gibi 64 bayt; tasani at
  void begin(long) {}
  void flush() {}
  int available(); int read(); float parseFloat();
  void yaz(const std::string &s);
  void print(const char *s) { yaz(s); }
  void print(char c) { yaz(std::string(1, c)); }
  void print(int v) { yaz(std::to_string(v)); }
  void print(unsigned v) { yaz(std::to_string(v)); }
  void print(long v) { yaz(std::to_string(v)); }
  void print(unsigned long v) { yaz(std::to_string(v)); }
  void print(double v, int k = 2) { char b[64]; snprintf(b, 64, "%.*f", k, v); yaz(std::isfinite(v) ? b : "nan"); }
  template <class T> void println(T v) { print(v); yaz("\r\n"); }
  void println(double v, int k) { print(v, k); yaz("\r\n"); }
  void println() { yaz("\r\n"); }
};
extern SeriSahte Serial;
