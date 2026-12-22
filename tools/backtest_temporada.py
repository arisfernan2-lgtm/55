"""Backtest SIMULADO, aislado del sistema real. Genera los consejos de partidos ya jugados caminando hacia adelante (cada bloque solo ve datos
anteriores) y los liquida con el resultado real. Trabaja en una copia de data/ dentro de una carpeta temporal: NO toca boletos.json ni el panel.
Salida única: data/backtest_temporada.json.  Uso: python tools/backtest_temporada.py [--desde 2025-08-01] [--bloque 14]"""
import os, sys, json, math, shutil, argparse, tempfile, pathlib, datetime as dt
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np, pandas as pd
import run_actualizar

ap = argparse.ArgumentParser(); ap.add_argument("--desde", default="2025-08-01"); ap.add_argument("--bloque", type=int, default=14); a = ap.parse_args()
ns = run_actualizar.cargar_motor()
tmp = pathlib.Path(tempfile.mkdtemp(prefix="bt_")); shutil.copytree(ROOT / "data", tmp / "data")
(tmp / "data" / "boletos.json").unlink(missing_ok=True)                    # registro vacío: nada de lo real se mezcla
ns["BOLETOS_CFG"]["ruta"] = str(tmp / "data" / "boletos.json"); ns["DB_PATH"] = str(tmp / "cache.db")
hist = ns["fetch_fduk_history"]()
dias = (pd.Timestamp.now().normalize() - pd.Timestamp(a.desde)).days
ns["RECON_CFG"]["max_ids"] = 10 ** 6
n = ns["reconstruir_consejos"](hist, dias=dias, bloque=a.bloque, hist_liq=hist)
db = json.load(open(tmp / "data" / "boletos.json", encoding="utf-8"))
cer = [c for c in db.get("consejos", []) if c.get("resultado") in (0, 1) and c.get("prob") is not None]
print(f"BACKTEST consejos generados={len(db.get('consejos', []))} cerrados={len(cer)}")
if not cer: raise SystemExit("sin consejos cerrados")
df = pd.DataFrame([{"liga": c["liga"], "fam": c["familia"], "f": c["fecha"], "p": float(c["prob"]), "y": int(c["resultado"] == 1), "nivel": c.get("nivel"), "mid": c["match_id"]} for c in cer])
corte = df["f"].sort_values().iloc[len(df) // 2]; df["mitad"] = np.where(df["f"] < corte, 1, 2)
def cel(g):
    n = len(g); ac = g["y"].mean(); p = g["p"].mean(); se = math.sqrt(max(ac * (1 - ac), 1e-9) / n)
    return {"n": int(n), "partidos": int(g["mid"].nunique()), "acierto": round(ac, 4), "prob_dicha": round(p, 4), "brecha": round(ac - p, 4), "ic95": round(1.96 * se, 4)}
def resumen(keys):
    out = []
    for k, g in df.groupby(keys):
        r = {"liga": k[0], "familia": k[1]} if isinstance(k, tuple) else {"grupo": k}
        r.update(cel(g)); h = [g[g["mitad"] == m] for m in (1, 2)]
        for m, x in zip((1, 2), h): r[f"h{m}"] = cel(x) if len(x) >= 8 else None
        r["confirmada"] = bool(r["h1"] and r["h2"] and r["h1"]["brecha"] - r["h1"]["ic95"] > 0 and r["h2"]["brecha"] > 0)   # sobresale en la 1ª mitad (fuera del margen) y se mantiene en la 2ª
        r["falla_confirmada"] = bool(r["h1"] and r["h2"] and r["h1"]["brecha"] + r["h1"]["ic95"] < 0 and r["h2"]["brecha"] < 0)
        out.append(r)
    return sorted(out, key=lambda r: -r["n"])
res = {"generado": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "aviso": "SIMULACIÓN walk-forward (bloques de %d días). No es dinero real ni resultados en vivo." % a.bloque,
       "desde": a.desde, "corte_mitades": str(corte), "n_cerrados": len(df), "partidos": int(df["mid"].nunique()), "global": cel(df),
       "por_familia": resumen("fam"), "por_liga": resumen("liga"), "celdas": resumen(["liga", "fam"])}
try:
    res["calibracion_familias"] = ns["calibracion_familias"](cer, min_n=30)
    res["roi_mercado"] = ns["roi_mercado"](db, hist)
except Exception as e:
    print("⚠ extras:", str(e)[:150])
(ROOT / "data").mkdir(exist_ok=True)
json.dump(res, open(ROOT / "data" / "backtest_temporada.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
print("BACKTEST global", res["global"]); print("confirmadas:", sum(c["confirmada"] for c in res["celdas"]), "fallas confirmadas:", sum(c["falla_confirmada"] for c in res["celdas"]), "de", len(res["celdas"]))
