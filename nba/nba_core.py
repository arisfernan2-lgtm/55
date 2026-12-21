"""NBA v1 (panel aparte). Datos: ESPN (resultados, calendario, lesiones) y The Odds API (1 consulta al día).
Modelo: Elo con margen de victoria + eficiencia ofensiva/defensiva (EWMA) + localía + descanso. Todo es PAPER TRADING: no hay ventaja demostrada."""
import json, math, os, statistics, datetime as dt
import requests

ESPN = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba"
ODDS = "https://api.the-odds-api.com/v4/sports/basketball_nba/odds"
CFG = {"elo0": 1500.0, "k": 20.0, "hca_elo": 70.0, "elo_por_punto": 28.0, "sd_margen": 12.0, "sd_total": 18.0, "alpha_pts": 0.08, "liga_pts": 114.0,
       "regresion_temporada": 0.33, "b2b_pts": 2.0, "peso_elo": 0.5, "hca_pts": 2.6,
       "edge_min": 0.03, "edge_max": 0.15, "ev_min": 3.0, "ev_max": 25.0, "max_picks": 3, "odds_horas": 20, "stake_pct": 1.0}
ALIAS = {"Los Angeles Clippers": "LA Clippers", "LA Clippers": "LA Clippers"}

def nombre(n): return ALIAS.get(n, n)
def phi(z): return 0.5 * (1 + math.erf(z / math.sqrt(2)))

# ---------------------------------------------------------------- datos
def _get(url, params=None, intentos=3):
    for i in range(intentos):
        try:
            r = requests.get(url, params=params, timeout=30)
            if r.status_code == 200: return r.json()
        except Exception: pass
    return None

def parse_evento(e):
    """Evento ESPN -> dict plano (o None si no es un partido válido)."""
    try:
        c = e["competitions"][0]["competitors"]; h = next(x for x in c if x["homeAway"] == "home"); a = next(x for x in c if x["homeAway"] == "away")
        est = (e.get("status") or e["competitions"][0].get("status") or {}).get("type", {}).get("name")
        fin = est == "STATUS_FINAL"
        sc = lambda x: (x.get("score", {}).get("value") if isinstance(x.get("score"), dict) else x.get("score"))
        pl, pv = sc(h), sc(a)
        if fin and (pl in (None, "") or pv in (None, "")): fin = False
        return {"id": str(e["id"]), "fecha": e["date"], "local": nombre(h["team"].get("displayName") or h["team"].get("name", "")), "visita": nombre(a["team"].get("displayName") or a["team"].get("name", "")),
                "pl": int(float(pl)) if fin else None, "pv": int(float(pv)) if fin else None, "final": bool(fin)}
    except Exception:
        return None

def bajar_temporadas(temporadas=(2026, 2027), get=_get):
    """Carga inicial: calendario completo de cada equipo (ESPN no acepta rangos de fechas en el marcador). Temporada 2026 = 2025-26."""
    j = get(f"{ESPN}/teams") or {}; ids = [t["team"]["id"] for t in j.get("sports", [{}])[0].get("leagues", [{}])[0].get("teams", [])]; out = {}
    for tid in ids:
        for t in temporadas:
            for e in (get(f"{ESPN}/teams/{tid}/schedule", {"season": t}) or {}).get("events", []):
                p = parse_evento(e)
                if p: out[p["id"]] = p
    return out

def bajar_partidos(desde, hasta, get=_get, inicial=False):
    """Incremental: un marcador por día (lo único que ESPN acepta). Con inicial=True baja las temporadas completas."""
    if inicial: return bajar_temporadas(get=get)
    out, d = {}, desde
    while d <= hasta:
        for e in (get(f"{ESPN}/scoreboard", {"dates": f"{d:%Y%m%d}"}) or {}).get("events", []):
            p = parse_evento(e)
            if p: out[p["id"]] = p
        d += dt.timedelta(days=1)
    return out

def bajar_lesiones(get=_get):
    j = get(f"{ESPN}/injuries") or {}; out = {}
    for t in j.get("injuries", []):
        L = [{"jugador": (i.get("athlete") or {}).get("displayName"), "estado": i.get("status"), "detalle": (i.get("shortComment") or "")[:140]} for i in t.get("injuries", [])]
        out[nombre(t.get("displayName", ""))] = L
    return out

# ---------------------------------------------------------------- modelo
def nuevo_estado():
    return {"elo": {}, "of": {}, "de": {}, "n": {}, "ult": {}, "temp": None}

def _g(d, k, v): return d.setdefault(k, v)

def prediccion(est, local, visita, fecha=None, cfg=CFG):
    """Margen esperado (local - visita), total esperado y probabilidades. fecha = date del partido (para el descanso)."""
    L = cfg["liga_pts"]
    eh, ea = est["elo"].get(local, cfg["elo0"]), est["elo"].get(visita, cfg["elo0"])
    m_elo = (eh - ea + cfg["hca_elo"]) / cfg["elo_por_punto"]
    oh, dh = est["of"].get(local, L), est["de"].get(local, L); oa, da = est["of"].get(visita, L), est["de"].get(visita, L)
    mu_h = oh + da - L + cfg["hca_pts"] / 2; mu_a = oa + dh - L - cfg["hca_pts"] / 2
    margen = cfg["peso_elo"] * m_elo + (1 - cfg["peso_elo"]) * (mu_h - mu_a)
    if fecha:
        for eq, signo in ((local, -1), (visita, 1)):
            u = est["ult"].get(eq)
            if u and (fecha - u).days <= 1: margen += signo * cfg["b2b_pts"]
    return {"margen": margen, "total": mu_h + mu_a, "p_local": phi(margen / cfg["sd_margen"]), "elo_local": eh, "elo_visita": ea}

def actualizar(est, p, cfg=CFG):
    """Incorpora un partido final al estado (Elo con margen de victoria + EWMA de puntos). Devuelve la predicción previa (para el backtest)."""
    h, a = p["local"], p["visita"]; f = dt.datetime.fromisoformat(p["fecha"].replace("Z", "+00:00")).date()
    pre = prediccion(est, h, a, f, cfg)
    mov = p["pl"] - p["pv"]; res = 1.0 if mov > 0 else 0.0
    eh, ea = est["elo"].get(h, cfg["elo0"]), est["elo"].get(a, cfg["elo0"]); dif = eh - ea + cfg["hca_elo"]
    mult = ((abs(mov) + 3) ** 0.8) / (7.5 + 0.006 * (dif if mov > 0 else -dif))
    delta = cfg["k"] * mult * (res - 1 / (1 + 10 ** (-dif / 400)))
    est["elo"][h] = eh + delta; est["elo"][a] = ea - delta
    al = cfg["alpha_pts"]; L = cfg["liga_pts"]
    for eq, pf, pc in ((h, p["pl"], p["pv"]), (a, p["pv"], p["pl"])):
        est["of"][eq] = (1 - al) * est["of"].get(eq, L) + al * pf; est["de"][eq] = (1 - al) * est["de"].get(eq, L) + al * pc
        est["n"][eq] = est["n"].get(eq, 0) + 1; est["ult"][eq] = f
    return pre

def temporada_de(fecha):
    d = dt.datetime.fromisoformat(fecha.replace("Z", "+00:00")); return d.year if d.month >= 9 else d.year - 1

def construir_estado(partidos, cfg=CFG):
    """Recorre los partidos finales en orden cronológico. Al cambiar de temporada regresa los Elo a la media. Devuelve (estado, backtest)."""
    est = nuevo_estado(); bt = []
    for p in sorted((x for x in partidos if x["final"] and x["pl"] is not None), key=lambda x: x["fecha"]):
        t = temporada_de(p["fecha"])
        if est["temp"] is not None and t != est["temp"]:
            for k in est["elo"]: est["elo"][k] = cfg["elo0"] + (1 - cfg["regresion_temporada"]) * (est["elo"][k] - cfg["elo0"])
        est["temp"] = t
        pre = actualizar(est, p, cfg)
        if min(est["n"].get(p["local"], 0), est["n"].get(p["visita"], 0)) > 8:
            bt.append({"p": pre["p_local"], "y": 1 if p["pl"] > p["pv"] else 0, "margen_real": p["pl"] - p["pv"], "margen_modelo": pre["margen"], "total_real": p["pl"] + p["pv"], "total_modelo": pre["total"]})
    return est, bt

def evaluar_backtest(bt):
    if not bt: return {"n": 0}
    y = [b["y"] for b in bt]; p = [min(max(b["p"], 1e-4), 1 - 1e-4) for b in bt]; n = len(bt); base = sum(y) / n
    br = sum((pi - yi) ** 2 for pi, yi in zip(p, y)) / n; b0 = sum((base - yi) ** 2 for yi in y) / n
    ll = -sum(yi * math.log(pi) + (1 - yi) * math.log(1 - pi) for pi, yi in zip(p, y)) / n
    tr = []
    for lo, hi in ((0, .35), (.35, .5), (.5, .65), (.65, .8), (.8, 1.01)):
        g = [b for b in bt if lo <= b["p"] < hi]
        if len(g) >= 10: tr.append({"tramo": f"{int(lo*100)}–{min(int(hi*100),100)}%", "n": len(g), "prob_modelo": round(sum(b['p'] for b in g) / len(g), 3), "ganó_local": round(sum(b['y'] for b in g) / len(g), 3)})
    mae_m = sum(abs(b["margen_real"] - b["margen_modelo"]) for b in bt) / n; mae_t = sum(abs(b["total_real"] - b["total_modelo"]) for b in bt) / n
    return {"n": n, "acierto": round(sum((b["p"] > .5) == bool(b["y"]) for b in bt) / n, 4), "brier": round(br, 4), "brier_base": round(b0, 4), "logloss": round(ll, 4),
            "mae_margen": round(mae_m, 2), "mae_total": round(mae_t, 2), "tramos": tr}

# ---------------------------------------------------------------- cuotas
def cargar_json(ruta, defecto):
    try: return json.load(open(ruta, encoding="utf-8"))
    except Exception: return defecto

def guardar_json(ruta, obj):
    os.makedirs(os.path.dirname(ruta) or ".", exist_ok=True)
    with open(ruta, "w", encoding="utf-8") as f: json.dump(obj, f, ensure_ascii=False, indent=1)

def cuotas_cache(clave, ruta, ahora=None, get=requests.get, cfg=CFG):
    """UNA consulta al día: si el archivo tiene menos de `odds_horas` horas, no se vuelve a pedir (cada consulta gasta 3 créditos)."""
    ahora = ahora or dt.datetime.now(dt.timezone.utc); c = cargar_json(ruta, None)
    if c and (ahora - dt.datetime.fromisoformat(c["consultado"])).total_seconds() < cfg["odds_horas"] * 3600: return c, "cache"
    if not clave: return c, "sin_clave"
    try:
        r = get(ODDS, params={"apiKey": clave, "regions": "eu", "markets": "h2h,spreads,totals", "oddsFormat": "decimal"}, timeout=30)
        if r.status_code != 200: return c, f"http_{r.status_code}"
        c = {"consultado": ahora.isoformat(), "creditos_restantes": r.headers.get("x-requests-remaining"), "partidos": r.json()}
        guardar_json(ruta, c); return c, "nueva"
    except Exception as e:
        return c, "error"

def _quitar_margen(precios):
    imp = [1 / p for p in precios]; s = sum(imp); return [i / s for i in imp]

def resumen_cuotas(g):
    """Partido de The Odds API -> consenso de mercado: prob. justa local, líneas de hándicap y total con su prob. justa y mejores cuotas."""
    H, A = nombre(g["home_team"]), nombre(g["away_team"]); ml, sp, tt = [], {}, {}
    for bm in g.get("bookmakers", []):
        for m in bm.get("markets", []):
            o = {nombre(x["name"]) if x["name"] not in ("Over", "Under") else x["name"]: x for x in m.get("outcomes", [])}
            try:
                if m["key"] == "h2h" and H in o and A in o: ml.append((o[H]["price"], o[A]["price"]))
                elif m["key"] == "spreads" and H in o and A in o: sp.setdefault(o[H]["point"], []).append((o[H]["price"], o[A]["price"]))
                elif m["key"] == "totals" and "Over" in o and "Under" in o: tt.setdefault(o["Over"]["point"], []).append((o["Over"]["price"], o["Under"]["price"]))
            except Exception: continue
    out = {"local": H, "visita": A, "inicio": g.get("commence_time"), "casas": len(g.get("bookmakers", []))}
    if ml:
        pj = [_quitar_margen(x)[0] for x in ml]; out["ml"] = {"p_local": statistics.mean(pj), "mejor_local": max(x[0] for x in ml), "mejor_visita": max(x[1] for x in ml), "n": len(ml)}
    if sp:
        ln = max(sp, key=lambda k: len(sp[k])); v = sp[ln]; out["sp"] = {"linea": ln, "p_local": statistics.mean(_quitar_margen(x)[0] for x in v), "mejor_local": max(x[0] for x in v), "mejor_visita": max(x[1] for x in v), "n": len(v)}
    if tt:
        ln = max(tt, key=lambda k: len(tt[k])); v = tt[ln]; out["tt"] = {"linea": ln, "p_over": statistics.mean(_quitar_margen(x)[0] for x in v), "mejor_over": max(x[0] for x in v), "mejor_under": max(x[1] for x in v), "n": len(v)}
    return out

# ---------------------------------------------------------------- picks y registro
def candidatos(pred, cu, cfg=CFG):
    """Mercados donde el modelo ve ventaja frente al mercado SIN margen y con cuota: edge = prob. modelo − prob. justa del mercado."""
    out = []
    def add(mercado, sel, linea, pm, pj, cuota):
        if cuota is None or pj is None: return
        edge = pm - pj; ev = (pm * cuota - 1) * 100
        out.append({"mercado": mercado, "seleccion": sel, "linea": linea, "prob_modelo": round(pm, 4), "prob_mercado": round(pj, 4), "cuota": cuota, "edge": round(edge, 4), "ev_pct": round(ev, 1)})
    if "ml" in cu:
        m = cu["ml"]; add("Ganador", cu["local"], None, pred["p_local"], m["p_local"], m["mejor_local"]); add("Ganador", cu["visita"], None, 1 - pred["p_local"], 1 - m["p_local"], m["mejor_visita"])
    if "sp" in cu:
        s = cu["sp"]; pl = phi((pred["margen"] + s["linea"]) / cfg["sd_margen"]); add("Hándicap", cu["local"], s["linea"], pl, s["p_local"], s["mejor_local"])
        add("Hándicap", cu["visita"], -s["linea"], 1 - pl, 1 - s["p_local"], s["mejor_visita"])
    if "tt" in cu:
        t = cu["tt"]; po = phi((pred["total"] - t["linea"]) / cfg["sd_total"]); add("Total", "Más", t["linea"], po, t["p_over"], t["mejor_over"]); add("Total", "Menos", t["linea"], 1 - po, 1 - t["p_over"], t["mejor_under"])
    return out

def elegir_picks(cands, cfg=CFG):
    """Un pick por partido, con ventaja pero sin ser sospechosa (edge o EV enormes casi siempre son cuota vieja o error)."""
    ok = [c for c in cands if cfg["edge_min"] <= c["edge"] <= cfg["edge_max"] and cfg["ev_min"] <= c["ev_pct"] <= cfg["ev_max"]]
    return sorted(ok, key=lambda c: -c["ev_pct"])

def liquidar(reg, partidos):
    """Marca resultado: 1 acertó, 0 falló, 2 anulado (push)."""
    n = 0; idx = {p["id"]: p for p in partidos}
    for r in reg:
        p = idx.get(r.get("game_id"))
        if r.get("resultado") is not None or not p or not p["final"]: continue
        mar = p["pl"] - p["pv"]; tot = p["pl"] + p["pv"]; esl = r["seleccion"] == p["local"]
        if r["mercado"] == "Ganador": res = 1 if (mar > 0) == esl else 0
        elif r["mercado"] == "Hándicap":
            v = (mar + r["linea"]) if esl else (-mar + r["linea"]); res = 1 if v > 0 else (2 if v == 0 else 0)
        else:
            res = 2 if tot == r["linea"] else (1 if (tot > r["linea"]) == (r["seleccion"] == "Más") else 0)
        r["resultado"] = res; n += 1
    return n

def roi_registro(reg):
    c = [r for r in reg if r.get("resultado") in (0, 1)]
    if not c: return {"n": 0, "ok": 0, "roi": None}
    ben = [(r["cuota"] - 1) if r["resultado"] == 1 else -1 for r in c]
    return {"n": len(c), "ok": sum(r["resultado"] == 1 for r in c), "roi": round(sum(ben) / len(ben), 4)}

def evaluar_vs_mercado(preds, partidos):
    """Predicciones guardadas ANTES del partido: ¿el modelo (Ganador) tuvo mejor Brier que el mercado sin margen? Es la prueba honesta de ventaja."""
    idx = {p["id"]: p for p in partidos}; f = [(v["p_modelo"], v["p_mercado"], 1 if idx[k]["pl"] > idx[k]["pv"] else 0) for k, v in preds.items()
        if k in idx and idx[k]["final"] and v.get("p_mercado") is not None]
    if not f: return {"n": 0}
    b = lambda i: sum((x[i] - x[2]) ** 2 for x in f) / len(f)
    return {"n": len(f), "brier_modelo": round(b(0), 4), "brier_mercado": round(b(1), 4), "modelo_mejor": bool(b(0) < b(1))}
