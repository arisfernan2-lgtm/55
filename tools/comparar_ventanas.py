"""Compara, FUERA DE MUESTRA, cuánta historia conviene usar: decaimiento xi (vida media) y corte duro por días.
Solo lectura sobre el sistema: escribe data/comparacion_ventanas.json. Uso: python tools/comparar_ventanas.py  (necesita internet: football-data.co.uk)."""
import json, os, sys, pathlib, itertools
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np, pandas as pd
import run_actualizar

ns = run_actualizar.cargar_motor()
hist = ns["fetch_fduk_history"]()
V4, wf, bp, ev = ns["V4"], ns["wf_predict_v4"], ns["build_probs_v4"], ns["eval_probs_v4"]
ts = hist["date"].max() - pd.Timedelta(days=365); te = hist["date"].max() + pd.Timedelta(days=1)
need = ["AvgH", "AvgD", "AvgA", "Avg>2.5", "Avg<2.5"]
VARIANTES = [("xi 0.0005 (vida media ~3.8 años)", 0.0005, 1500), ("xi 0.0010 (~1.9 años)", 0.0010, 1500), ("ACTUAL xi 0.0020 (~1 año)", 0.0020, 1500),
             ("xi 0.0040 (~6 meses)", 0.0040, 1500), ("xi 0.0080 (~3 meses)", 0.0080, 1500),
             ("corte duro 2 temporadas (730 d), xi 0.0020", 0.0020, 730), ("corte duro 1 temporada (365 d), xi 0.0020", 0.0020, 365)]
res = []
for nombre, xi, win in VARIANTES:
    try:
        pred = wf(hist, ts, te, xi=xi, window_days=win)
        d = hist.loc[pred.index]; ok = d[need].notna().all(axis=1) & (pred["neff"] >= 8); pred, d = pred[ok], d[ok]
        P, _ = bp(pred, d, use_market=False); r = ev(P, d)
        res.append({"variante": nombre, "xi": xi, "window_days": win, **r}); print(nombre, r, flush=True)
    except Exception as e:
        print("ERROR", nombre, e, flush=True)
(ROOT / "data").mkdir(exist_ok=True)
json.dump({"test_desde": str(ts.date()), "test_hasta": str(te.date()), "nota": "menor logloss/rps/brier = mejor; solo modelo propio (sin mercado), mismos partidos para todas las variantes",
           "resultados": res}, open(ROOT / "data" / "comparacion_ventanas.json", "w"), indent=1, ensure_ascii=False)
