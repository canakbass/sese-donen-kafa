"""Butun adimlarin kullandigi ortak parcalar: kart baglantisi, dosya yerleri, oznitelik adlari."""
import os
import subprocess
import sys
import time
from pathlib import Path

import serial

import port

KOK = Path(__file__).resolve().parents[1]
VERI = Path(os.environ.get("KAFA_VERI", KOK / "veri" / "arduino_v2"))
SONUC = Path(os.environ.get("KAFA_SONUC", KOK / "sonuclar"))
YAZILIM = KOK / "arduino" / "kafa"
MODEL_H = Path(os.environ.get("KAFA_MODEL_H", YAZILIM / "model.h"))
KART = "arduino:avr:uno"
SEED = 68

SIDDET = ["ilk_fark_db", "fark_db", "tepe_fark_db"]
ZAMAN = ["gecikme_us", "ilinti_egim", "ilinti"]
BICIM = ["sure_ms", "seviye_db", "ort_seviye_db", "tepe_faktor", "zcr_hz"]
OZELLIK = BICIM + SIDDET + ZAMAN                # karttaki sirayla ayni (ozellik.h)
PENCERE = 192

YONLER = ["sol", "on", "sag"]
TURLER = ["alkis", "islik"]
YON_YAZI = {"sol": "SOL", "on": "ÖN", "sag": "SAĞ"}
TUR_YAZI = {"alkis": "ALKIŞ", "islik": "ISLIK"}
BEKLE = float(os.environ.get("KAFA_BEKLE", 1))  # yalniz kartsiz denemede kisaltilir


def uyu(s):
    time.sleep(s * BEKLE)


def yukle():
    """kafa yazilimini derleyip Arduino'ya yukler."""
    print("Arduino'ya yükleniyor...", flush=True)
    if os.environ.get("KAFA_PORT"):
        print("(benzetim: yükleme atlandı)")
        return
    for deneme in range(3):                      # ilk deneme ara sira tutmuyor
        r = subprocess.run(["arduino-cli", "compile", "--upload", "-p", port.bul(), "-b", KART, str(YAZILIM)],
                           capture_output=True, text=True)
        if not r.returncode:
            break
        time.sleep(2)
    else:
        sys.exit("Yüklenemedi. USB kablosunu çıkar tak, tekrar dene.\n" + (r.stderr or r.stdout)[-600:])
    print("Yüklendi.")


class Kart:
    def __init__(self, kip=None):
        self._ac()
        if not self._hazir_mi():
            print("Kartta başka bir yazılım var.")
            self.s.close()
            yukle()
            self._ac()
            if not self._hazir_mi():
                sys.exit("Kart cevap vermiyor. USB kablosunu çıkar tak, tekrar dene.")
        if kip:
            self.kip(kip)

    def _ac(self):
        try:
            self.s = serial.Serial(port.bul(), 500000, timeout=0.2)
        except serial.SerialException as h:
            sys.exit(f"Porta bağlanılamadı ({h}). Başka bir pencerede açık olabilir, onu kapat.")

    def _hazir_mi(self):
        son = time.time() + 8
        sordu = time.time() + 4
        while time.time() < son:
            if self.satir().startswith("#HAZIR kip="):
                return True
            if time.time() > sordu:
                self.s.write(b"D")
                sordu = son + 1
        return False

    def satir(self):
        return self.s.readline().decode("ascii", "replace").strip()

    def bekle(self, bas, sure=8):
        son = time.time() + sure
        while time.time() < son:
            r = self.satir()
            if r.startswith(bas):
                return r
        sys.exit(f"Kart cevap vermedi ({bas}). USB kablosunu çıkar tak, tekrar dene.")

    def kip(self, k):
        self.s.write(k.encode())
        return self.bekle("#HAZIR")

    def isaret(self):
        """LED iki kez yanip soner; kart sessizligi olcer ve dinlemeye baslar."""
        self.s.reset_input_buffer()
        self.s.write(b"B")
        self.bekle("#BASLA")

    def olay(self, sure):
        """Bir ses bekler. Donus: sozluk ya da None (sure doldu)."""
        son = time.time() + sure
        while time.time() < son:
            r = self.satir()
            if r.startswith("O,"):
                p = r.split(",")
                if len(p) != 4 + len(OZELLIK) + 2:
                    continue
                try:
                    o = {"kirpilan": int(p[2]), "uzun": int(p[3])}
                    o.update(zip(OZELLIK, map(float, p[4:4 + len(OZELLIK)])))
                except ValueError:
                    continue
                o["yon_tahmin"], o["tur_tahmin"] = p[-2], p[-1]
                return o
        return None

    def pencere(self):
        p = self.bekle("W,", 3).split(",")[1:]
        return [int(x) for x in p] if len(p) == 2 * PENCERE else None

    def siniflandir(self, f):
        """Verilen oznitelikleri karttaki modele sorar."""
        self.s.reset_input_buffer()
        self.s.write(b"X")
        self.bekle("#X")
        for v in f:
            self.s.write(f"{v:.4f} ".encode())
            time.sleep(0.002)
        self.s.write(b"\n")
        return self.bekle("X,").split(",")[1:3]

    def kapat(self):
        self.s.close()


def geri_say(yazi, sn):
    for k in range(sn, 0, -1):
        print(f"\r  {yazi}  {k} ", end="", flush=True)
        uyu(1)
    print("\r" + " " * (len(yazi) + 10) + "\r", end="", flush=True)
