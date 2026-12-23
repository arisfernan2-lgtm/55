"""Compara, FUERA DE MUESTRA, variantes del 'xG aproximado' con tiros (football-data.co.uk):
peso de tiros en el objetivo de entrenamiento (shot_w) y si se suman tiros fuera (HS-HST) con un peso k.
Solo lectura sobre el sistema: escribe data/comparacion_xg_proxy.json."""
import json, sys, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np, pandas as pd
import run_actualizar

ns = run_actualizar.cargar_motor()
hist0 = ns["fetch_fduk_history"]()
wf, bp, ev = ns["wf_predict_v4"], ns["build_probs_v4"], ns["eval_probs_v4"]
ts = hist0["date"].max() - pd.Timedelta(days=365); te = hist0["date"].max() + pd.Timedelta(days=1)
need = ["AvgH", "AvgD", "AvgA", "Avg>2.5", "Avg<2.5"]
VAR = [("sin tiros (solo goles)", 0.0, 0.0), ("ACTUAL: tiros a puerta w0.30", 0.30, 0.0),
       ("tiros a puerta w0.50", 0.50, 0.0), ("tiros a puerta w0.70", 0.70, 0.0),
       ("puerta+fuera(0.15) w0.30", 0.30, 0.15), ("puerta+fuera(0.15) w0.50", 0.50, 0.15),
       ("puerta+fuera(0.30) w0.50", 0.50, 0.30), ("puerta+fuera(0.30) w0.70", 0.70, 0.30)]
res = []
for nombre, w, k in VAR:
    try:
        h = hist0.copy()
        if k > 0 and {"HS", "AS"} <= set(h.columns):
            h["HST"] = h["HST"] + k * (h["HS"] - h["HST"]).clip(lower=0)
            h["AST"] = h["AST"] + k * (h["AS"] - h["AST"]).clip(lower=0)
        pred = wf(h, ts, te, shot_w=w)
        d = h.loc[pred.index]; ok = d[need].notna().all(axis=1) & (pred["neff"] >= 8); pred, d = pred[ok], d[ok]
        P, _ = bp(pred, d, use_market=False); r = ev(P, d)
        res.append({"variante": nombre, "shot_w": w, "k_fuera": k, "n": int(len(d)), **r}); print(nombre, r, flush=True)
    except Exception as e:
        print("ERROR", nombre, e, flush=True)
(ROOT / "data").mkdir(exist_ok=True)
json.dump({"test_desde": str(ts.date()), "test_hasta": str(te.date()), "nota": "menor logloss/rps/brier = mejor; solo modelo propio (sin mercado), mismos partidos en todas",
           "resultados": res}, open(ROOT / "data" / "comparacion_xg_proxy.json", "w"), indent=1, ensure_ascii=False)
