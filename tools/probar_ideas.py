"""Prueba AISLADA de 3 ideas (Gemini, 28-dic-2026) sobre los consejos reconstruidos de la temporada (walk-forward, sin ver el futuro):
 (5) encoger 'Valor de precio' hacia el mercado; (6) efecto del árbitro en tarjetas/faltas; (1) congestión de calendario.
No toca boletos.json ni el panel. Salida: data/prueba_ideas.json."""
import sys, json, math, shutil, tempfile, pathlib, datetime as dt
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import numpy as np, pandas as pd
import run_actualizar

DESDE = sys.argv[1] if len(sys.argv) > 1 else "2025-08-01"
ns = run_actualizar.cargar_motor()
tmp = pathlib.Path(tempfile.mkdtemp(prefix="id_")); shutil.copytree(ROOT / "data", tmp / "data")
(tmp / "data" / "boletos.json").unlink(missing_ok=True)
ns["BOLETOS_CFG"]["ruta"] = str(tmp / "data" / "boletos.json"); ns["DB_PATH"] = str(tmp / "cache.db")
hist = ns["fetch_fduk_history"]().sort_values("date").reset_index(drop=True)
ns["RECON_CFG"]["max_ids"] = 10 ** 6
ns["reconstruir_consejos"](hist, dias=(pd.Timestamp.now().normalize() - pd.Timestamp(DESDE)).days, bloque=14, hist_liq=hist)
db = json.load(open(tmp / "data" / "boletos.json", encoding="utf-8"))
C = [c for c in db["consejos"] if c.get("resultado") in (0, 1) and c.get("prob") is not None]
print("consejos cerrados:", len(C))

# ---- características del partido calculadas SOLO con partidos anteriores
h = hist.copy(); h["dia"] = h["date"].dt.strftime("%Y-%m-%d")
h["k"] = h["dia"] + "|" + h["home"].astype(str) + "|" + h["away"].astype(str)
def previo(col, grupo, k=8):
    v = h[col]; g = h.groupby(grupo)
    s = g[col].cumsum() - v.fillna(0); n = g[col].cumcount() - 0
    nn = g[col].transform(lambda x: x.notna().cumsum()) - v.notna().astype(int)
    return s, nn
h["card"] = h["HY"] + h["AY"]; h["foul"] = h["HF"] + h["AF"]
for col in ("card", "foul"):
    h["Referee"] = h["Referee"].astype(str).str.strip()
    rs, rn = previo(col, "Referee"); ls, ln = previo(col, "league_code")
    lg = (ls / ln.replace(0, np.nan))
    h[f"f_{col}"] = ((rs + 8 * lg) / (rn + 8)) / lg
# descanso (días desde el partido anterior) de cada equipo
largo = pd.concat([h[["date", "home"]].rename(columns={"home": "eq"}).assign(lado="h", i=h.index), h[["date", "away"]].rename(columns={"away": "eq"}).assign(lado="a", i=h.index)]).sort_values("date")
largo["desc"] = largo.groupby("eq")["date"].diff().dt.days
h["desc_h"] = largo[largo.lado == "h"].set_index("i")["desc"]; h["desc_a"] = largo[largo.lado == "a"].set_index("i")["desc"]
H = h.set_index("k")
rows = []
for c in C:
    k = f"{c['fecha']}|{c['local']}|{c['visitante']}"
    if k not in H.index: continue
    r = H.loc[k]; r = r.iloc[0] if isinstance(r, pd.DataFrame) else r
    sp = c.get("spec", {}); over = sp.get("op") == "over"; tot = sp.get("tipo") == "total" and sp.get("ambito") == "total" and sp.get("op") in ("over", "under")
    p, y = float(c["prob"]), int(c["resultado"] == 1)
    rows.append({"f": c["fecha"], "fam": c["familia"], "stat": sp.get("stat"), "tot": tot, "res": sp.get("res") if sp.get("tipo") == "resultado" else None,
                 "p": p, "y": y, "po": p if over else 1 - p, "yo": y if over else 1 - y, "f_card": r["f_card"], "f_foul": r["f_foul"],
                 "mind": np.nanmin([r["desc_h"], r["desc_a"]]) if not (np.isnan(r["desc_h"]) and np.isnan(r["desc_a"])) else np.nan,
                 "pm": {"1": r["AvgH"], "X": r["AvgD"], "2": r["AvgA"]}.get(sp.get("res")) if sp.get("tipo") == "resultado" else None,
                 "odds": (r["AvgH"], r["AvgD"], r["AvgA"])})
D = pd.DataFrame(rows); print("emparejados con histórico:", len(D), "de", len(C))
corte = D["f"].sort_values().iloc[len(D) // 2]; D["mitad"] = np.where(D["f"] < corte, 1, 2)
out = {"generado": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "desde": DESDE, "n_consejos": len(C), "n_emparejados": len(D),
       "aviso": "SIMULACIÓN. Tres pruebas sobre la misma muestra: con 3 pruebas, un resultado 'significativo' puede ser azar. Hace falta que se repita en las dos mitades."}

def pendiente(x, y):
    m = x.notna() & y.notna(); x, y = x[m], y[m]
    if len(x) < 30 or x.std() == 0: return None
    b = np.polyfit(x, y, 1)[0]; res = y - np.polyval(np.polyfit(x, y, 1), x); se = math.sqrt((res ** 2).sum() / (len(x) - 2) / ((x - x.mean()) ** 2).sum())
    return {"n": int(len(x)), "pendiente": round(float(b), 4), "t": round(float(b / se), 2)}

# ---- Idea 6: árbitro (residual del lado 'más de' vs factor del árbitro)
i6 = {}
for nom, stat, col in (("tarjetas", "tarjetas", "f_card"), ("faltas", "faltas", "f_foul")):
    d = D[D.tot & (D.stat == stat)].copy(); d["r"] = d["yo"] - d["po"]; d["x"] = d[col] - 1
    r = {"todo": pendiente(d["x"], d["r"]), "h1": pendiente(d[d.mitad == 1]["x"], d[d.mitad == 1]["r"]), "h2": pendiente(d[d.mitad == 2]["x"], d[d.mitad == 2]["r"])}
    d = d.dropna(subset=["x"]); 
    if len(d) > 60:
        q = pd.qcut(d["x"], 3, labels=["árbitro suave", "medio", "árbitro duro"], duplicates="drop")
        r["terciles"] = {str(k): {"n": int(len(g)), "mas_de_real": round(float(g.yo.mean()), 4), "mas_de_dicho": round(float(g.po.mean()), 4)} for k, g in d.groupby(q, observed=True)}
    i6[nom] = r
out["idea6_arbitro"] = {"lectura": "pendiente>0 y t>2 en las dos mitades = el árbitro aporta información que el sistema no usa; terciles: el árbitro duro debería superar lo dicho en 'más de'.", **i6}

# ---- Idea 1: congestión (descanso <=3 días en alguno de los dos equipos)
i1 = {}
for stat in ["goles", "sot", "tiros", "corners", "tarjetas", "faltas"]:
    d = D[D.tot & (D.stat == stat) & D.mind.notna()].copy(); d["r"] = d["yo"] - d["po"]; d["cong"] = (d["mind"] <= 3).astype(int)
    if d.cong.sum() < 30: continue
    a, b = d[d.cong == 1]["r"], d[d.cong == 0]["r"]; dif = a.mean() - b.mean(); se = math.sqrt(a.var() / len(a) + b.var() / len(b))
    hh = {m: round(float(d[(d.cong == 1) & (d.mitad == m)]["r"].mean() - d[(d.cong == 0) & (d.mitad == m)]["r"].mean()), 4) for m in (1, 2)}
    i1[stat] = {"n_congestion": int(len(a)), "n_normal": int(len(b)), "dif_mas_de": round(float(dif), 4), "t": round(float(dif / se), 2), "por_mitad": hh}
out["idea1_congestion"] = {"lectura": "dif>0 = con descanso <=3 días salen MÁS 'más de' de lo dicho (el sistema no ve la fatiga/rotación); <0 al revés.", **i1}

# ---- Idea 5: encoger hacia el mercado (1X2 con cuota de cierre)
def devig(o):
    q = np.array([1 / x for x in o]); return q / q.sum()
S = D[D.res.notna() & D.pm.notna()].copy()
def pmk(r): 
    q = devig(r["odds"]); return q[{"1": 0, "X": 1, "2": 2}[r["res"]]]
S = S[S.odds.map(lambda t: not any(np.isnan(t)))]; S["pmk"] = S.apply(pmk, axis=1)
def brier(w, g): return float((((w * g.p + (1 - w) * g.pmk) - g.y) ** 2).mean())
i5 = {}
for nom, g in (("valor_de_precio", S[S.fam == "Valor de precio"]), ("resultado_1x2", S[S.fam == "Resultado"]), ("todos_1x2", S)):
    if len(g) >= 30:
        i5[nom] = {"n": int(len(g)), "acierto": round(float(g.y.mean()), 4), "prob_modelo": round(float(g.p.mean()), 4), "prob_mercado": round(float(g.pmk.mean()), 4),
                   "brier_por_peso_del_modelo": {str(w): round(brier(w, g), 5) for w in (0, 0.25, 0.5, 0.75, 1)}}
out["idea5_encoger_al_mercado"] = {"lectura": "peso_del_modelo=1 es lo actual; 0 = solo mercado. Si el Brier baja al reducir el peso, conviene encoger. Brier menor = mejor.", **i5}
json.dump(out, open(ROOT / "data" / "prueba_ideas.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
print(json.dumps(out, ensure_ascii=False, indent=1, default=str)[:6000])
