// kafa.ino'yu PC'de calistirir. Ses: yon/tur/uzaklik verilen sentetik alkis ve islik.
// Kullanim: benzetim <komut_fifo> ; FIFO'ya "sol alkis 100\n" yazilinca 1 ses calinir.
// DIKKAT: sentetik ses yalniz yazilimi sinar, gercek basari hakkinda bir sey soylemez.
#include "Arduino.h"
#include "../arduino/kafa/ozellik.h"
#include <fcntl.h>
#include <poll.h>
#include <unistd.h>
#include <chrono>
#include <random>
#include <vector>
#define BENZETIM 1
uint64_t simUs = 0; int simServo = 1472, simLed = 0; SeriSahte Serial;
static double hiz = 1; static int fifo = -1;
static std::mt19937 rng(68);
static double gauss() { static std::normal_distribution<double> d; return d(rng); }
static double uni(double a, double b) { return std::uniform_real_distribution<double>(a, b)(rng); }

struct Ses { bool var = false; uint64_t t0; int yon, tur; double uzak, guc, f0, sure, faz; std::vector<double> g; } ses;
static double mic(double t, double kazanc) {          // sesin bir mikrofondaki degeri (mV)
  if (t < 0) return 0;
  double v = 0;
  if (ses.tur == 0) {                                 // alkis: 8 ms sonumlu gurultu + yanki
    double x = t * 20000; size_t i = (size_t)x;
    if (i + 1 < ses.g.size()) v = (ses.g[i] * (1 - (x - i)) + ses.g[i + 1] * (x - i)) * (exp(-t / 0.004) + 0.12 * exp(-t / 0.05));
  } else if (t < ses.sure) {
    double zarf = std::min(1.0, std::min(t / 0.04, (ses.sure - t) / 0.04));
    v = 0.6 * zarf * sin(2 * M_PI * ses.f0 * t + ses.faz);
  }
  return v * ses.guc * kazanc * 100 / ses.uzak;
}
void simIlerle(uint64_t us) {
  simUs += us;
  static uint64_t son = 0;
  static auto bas = std::chrono::steady_clock::now();
  if (simUs - son < 2000) return;
  son = simUs;
  pollfd p = {0, POLLIN, 0};
  while (poll(&p, 1, 0) > 0) {
    unsigned char c; if (::read(0, &c, 1) != 1) exit(0);
    if (Serial.n < 64) Serial.tampon[(Serial.bas + Serial.n++) % 64] = c;
  }
  static std::string sat; char c;
  while (fifo >= 0 && ::read(fifo, &c, 1) == 1) {
    if (c != '\n') { sat += c; continue; }
    char y[8], t[8]; double u = 100;
    if (sscanf(sat.c_str(), "%7s %7s %lf", y, t, &u) >= 2) {
      ses.var = true; ses.t0 = simUs + 100000; ses.uzak = u;
      ses.yon = !strcmp(y, "sol") ? 0 : !strcmp(y, "on") ? 1 : 2; ses.tur = !strcmp(t, "islik");
      ses.guc = uni(40, 90); ses.f0 = uni(1200, 2200); ses.sure = uni(0.3, 0.8); ses.faz = uni(0, 6);
      ses.g.resize(12000); double a = 0; for (auto &x : ses.g) { a = 0.5 * a + gauss(); x = a; }
    }
    sat.clear();
  }
  double hedef = simUs / 1e6 / hiz, simdi = std::chrono::duration<double>(std::chrono::steady_clock::now() - bas).count();
  if (hedef > simdi) usleep((hedef - simdi) * 1e6);
}
int SeriSahte::available() { if (!n) simIlerle(10); return n; }
int SeriSahte::read() { if (!n) return -1; int c = tampon[bas]; bas = (bas + 1) % 64; n--; return c; }
float SeriSahte::parseFloat() {
  std::string s; uint64_t t0 = simUs;
  while (simUs - t0 < 1000000) {
    if (!available()) continue;
    char c = tampon[bas];
    if (strchr("-0123456789.", c)) { s += c; read(); } else if (s.empty()) read(); else break;
  }
  return atof(s.c_str());
}
void SeriSahte::yaz(const std::string &s) { if (::write(1, s.data(), s.size()) < 0) exit(0); simIlerle(s.size() * 20); }

extern bool ref5;
static inline uint16_t cevir(uint8_t kanal) {         // kanal 1 = sol, 0 = sag; kasten ESIT DEGIL
  bool sol = kanal == 1;
  double t = ((double)simUs - (double)ses.t0) / 1e6 + (sol ? 0 : 26e-6);
  double isaret = ses.yon - 1.0;                      // -1 sol, 0 on, +1 sag
  double v = ses.var ? mic(t - (sol ? 1 : -1) * isaret * 58e-6, pow(10, -(sol ? 1 : -1) * isaret * 2.0 / 20)) : 0;
  double mv = (sol ? 1800 + 1.0 * v : 1300 + 0.5 * v) + gauss() * (sol ? 3 : 2);
  mv -= simLed ? 6 : 0;                               // olculdu: LED yaninca iki kanal ~6 mV duser
  mv += 8 * sin(2 * M_PI * 0.7 * simUs / 1e6) * (sol ? 0 : 1);   // sag kanal yavas oynuyor
  double s = mv / (ref5 ? 5000 : 1100) * 1024;
  return s < 0 ? 0 : s > 1023 ? 1023 : (uint16_t)s;
}
static inline void adimBekle(bool) { simIlerle(CIFT_US); }
static void adimSifirla() {}
#include "../arduino/kafa/kafa.ino"
int main(int argc, char **argv) {
  if (argc > 1) fifo = open(argv[1], O_RDONLY | O_NONBLOCK);
  if (getenv("SIM_HIZ")) hiz = atof(getenv("SIM_HIZ"));
  setup(); for (;;) loop();
}
