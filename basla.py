#!/usr/bin/env python3
"""Sese donen kafa: butun adimlar bu menuden."""
import os
import subprocess
from pathlib import Path

KOK = Path(__file__).resolve().parent
PY = KOK / ".venv" / "bin" / "python"
ADIM = {"1": ("Mikrofon ayarı", "mikrofon_ayari.py"), "2": ("Veri toplama (150 ses)", "veri_topla.py"),
        "3": ("Eğitim + karta yükleme", "egit.py"), "4": ("Saha testi (24 deneme)", "saha.py"),
        "5": ("Kaggle klasörünü hazırla", "kaggle_paketi.py")}

while True:
    print("\n--- SESE DÖNEN KAFA ---")
    for n, (ad, _) in ADIM.items():
        print(f"  {n}) {ad}")
    try:
        c = input("  Numara (çıkış: Enter): ").strip()
        if not c:
            break
        if c in ADIM:
            p = subprocess.Popen([str(PY), str(KOK / "kod" / ADIM[c][1])], env={**os.environ, "PYTHONUNBUFFERED": "1"})
            while True:
                try:
                    p.wait()
                    break
                except KeyboardInterrupt:      # Ctrl+C'yi adim kendisi karsilar
                    pass
    except (KeyboardInterrupt, EOFError):
        break
