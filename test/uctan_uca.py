"""Kartsiz uctan uca deneme: sahte kart + sahte kullanici. Gercek veri ve deftere DOKUNMAZ.
Kullanim: .venv/bin/python test/uctan_uca.py <gecici_klasor>
"""
import os
import pty
import re
import subprocess
import sys
import termios
import threading
import time
import tty
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
G = Path(sys.argv[1]).resolve()
G.mkdir(parents=True, exist_ok=True)
PY = KOK / ".venv" / "bin" / "python"
HIZ = 4


def derle(model=None):
    inc = G / "inc"
    subprocess.run(["rm", "-rf", inc], check=True)
    subprocess.run(["cp", "-r", KOK / "arduino" / "kafa", inc], check=True)
    if model:
        subprocess.run(["cp", model, inc / "model.h"], check=True)
    kaynak = (KOK / "test" / "benzetim.cpp").read_text().replace("../arduino/kafa/", str(inc) + "/")
    (G / "b.cpp").write_text(kaynak)
    subprocess.run(["g++", "-O1", "-std=c++17", "-I", KOK / "test" / "sahte", G / "b.cpp", "-o", G / "sim"], check=True)


class Dunya:
    def __init__(self):
        self.fifo = G / "ses"
        self.fifo.unlink(missing_ok=True)
        os.mkfifo(self.fifo)
        m, self.kole = pty.openpty()
        tty.setraw(self.kole, termios.TCSANOW)
        self.p = subprocess.Popen([G / "sim", self.fifo], stdin=m, stdout=m, env={**os.environ, "SIM_HIZ": str(HIZ)})
        self.f = os.open(self.fifo, os.O_RDWR)
        self.env = {**os.environ, "KAFA_PORT": os.ttyname(self.kole), "KAFA_VERI": str(G / "veri"), "KAFA_SONUC": str(G / "sonuc"),
                    "KAFA_MODEL_H": str(G / "model.h"), "KAFA_TAHMIN": str(G / "tahmin.md"), "KAFA_BEKLE": "0.02", "PYTHONUNBUFFERED": "1"}

    def cal(self, yon, tur, cm=100):
        os.write(self.f, f"{yon} {tur} {cm}\n".encode())

    def kos(self, dosya, tepki, *arg, sure=900):
        p = subprocess.Popen([PY, KOK / "kod" / dosya, *arg], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=self.env)
        threading.Timer(sure, p.kill).start() if sure < 900 else None
        metin, yeni = "", ""
        while True:
            b = os.read(p.stdout.fileno(), 4096)
            if not b:
                break
            b = b.decode("utf-8", "replace")
            metin += b
            yeni += b
            if tepki(yeni, lambda s: (p.stdin.write(s.encode()), p.stdin.flush())):
                yeni = ""
        return p.wait(), metin

    def kapat(self):
        self.p.kill()
        os.close(self.f)


YON = {"SOL": "sol", "ÖN": "on", "SAĞ": "sag"}
durum = {}


def topla_tepki(d):
    def t(y, yaz):
        if m := re.search(r"DURAK \d+/\d+:\s+(\S+) taraf,\s+(\d+) cm", y):
            durum.update(yon=YON[m[1]], cm=int(m[2]))
        if y.endswith("yerine geç: ") or y.endswith("tekrarla: "):
            yaz("\n")
            return True
        if m := re.search(r"5 kez (ALKIŞ|ISLIK)", y):
            durum["tur"] = "alkis" if m[1] == "ALKIŞ" else "islik"
            durum["bekle"] = True
        if durum.get("bekle") and "hazırlan  1" in y:
            durum["bekle"] = False
            threading.Timer(0.8, d.cal, (durum["yon"], durum["tur"], durum["cm"])).start()
            return True
        if re.search(r"[1-4]/5 .*üstünde", y):
            threading.Timer(0.15, d.cal, (durum["yon"], durum["tur"], durum["cm"])).start()
            return True
        return False
    return t


def saha_tepki(d):
    def t(y, yaz):
        if "[100]: " in y:
            yaz("\n")
            return True
        if m := re.search(r"/24:\s+(\S+) taraftan\s+(ALKIŞ|ISLIK)", y):
            durum.update(yon=YON[m[1]], tur="alkis" if m[2] == "ALKIŞ" else "islik")
            if "ŞİMDİ" in y:
                d.cal(durum["yon"], durum["tur"])
                return True
        return False
    return t


def main():
    derle()
    d = Dunya()
    sayac = {"n": 0, "t": 0.0}

    def ayar(y, yaz):
        if time.time() - sayac["t"] > 1 and sayac["n"] < 6 and "seviye" in y:
            sayac.update(n=sayac["n"] + 1, t=time.time())
            d.cal("on", "alkis")
            return True
        return False
    _, m = d.kos("mikrofon_ayari.py", ayar, sure=12)
    print("--- 1 AYAR\n" + "\n".join(s.split("\r")[-1] for s in m.splitlines() if "SOL:" in s or ">>>" in s))
    r, m = d.kos("veri_topla.py", topla_tepki(d))
    print("--- 2 VERI", r, "\n" + m[-600:])
    d.kapat()

    def egit(y, yaz):
        if y.endswith("? "):
            yaz("deneme\n")
            return True
        return False
    r, m = d.kos("egit.py", egit, "--kartsiz")
    print("--- 3 EGITIM", r, "\n" + m)
    derle(G / "model.h")
    d = Dunya()
    r, m = d.kos("saha.py", saha_tepki(d))
    print("--- 4 SAHA", r, "\n" + m[-1100:])
    d.kapat()


main()
