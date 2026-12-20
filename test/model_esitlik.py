"""model.h'nin Python modeliyle ayni karari verdigini zor (gurultulu) veride sinar: agac ve sinir agi."""
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "kod"))
import egit
from ortak import OZELLIK, TURLER, YONLER

veri, G = Path(sys.argv[1]), Path(sys.argv[2])
d = pd.read_csv(veri)
rng = np.random.default_rng(68)
X = d[OZELLIK] + rng.normal(size=(len(d), len(OZELLIK))) * d[OZELLIK].std().to_numpy() * 1.0
X = X.round(4).astype("float32")
for ad in ("agac", "sinir_agi"):
    kod, P = "", []
    for h, adlar in (("yon", YONLER), ("tur", TURLER)):
        y = d[h].to_numpy()
        m = egit.ara(ad, 5).fit(X, y, groups=d.tur_no).best_estimator_
        kod += (egit.agac_c if ad == "agac" else egit.ag_c)(m, adlar, h) + "\n"
        P.append([adlar.index(v) for v in m.predict(X)])
    metin = "#pragma once\n#define MODEL_VAR 1\nconst float MIN_SEVIYE_DB = 0.0f;\n" + kod
    (G / f"model_{ad}.h").write_text(metin)
    (G / "m.cpp").write_text('#include <cstdio>\n#include <cstdint>\n#define PROGMEM\n#define pgm_read_float(p) (*(p))\n'
                             f'#include "model_{ad}.h"\nint main(){{float f[11];while(1){{for(int i=0;i<11;i++)if(scanf("%f",f+i)!=1)return 0;'
                             'printf("%d %d\\n",yonTahmin(f),turTahmin(f));}}')
    subprocess.run(["g++", str(G / "m.cpp"), "-o", str(G / "m")], check=True)
    c = subprocess.run([str(G / "m")], input="\n".join(" ".join(f"{v:.9g}" for v in r) for r in X.to_numpy()), capture_output=True, text=True).stdout
    c = np.array([list(map(int, s.split())) for s in c.splitlines()])
    print(f"{ad}: {(c == np.array(P).T).all(axis=1).sum()}/{len(d)} ses ayni karar")
