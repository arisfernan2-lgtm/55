"""Estadísticas de fútbol por partido y por jugador desde la API pública de ESPN (no oficial; uso personal).
Solo lectura sobre el resto del sistema: guarda en data/espn_futbol.json y resume en data/espn_resumen.json."""
import json, os, time, datetime as dt
from concurrent.futures import ThreadPoolExecutor
import requests

BASE = "https://site.api.espn.com/apis/site/v2/sports/soccer"
LIGAS = {"eng.1": "Premier League", "eng.2": "Championship", "esp.1": "La Liga", "esp.2": "La Liga 2",
         "ger.1": "Bundesliga", "ger.2": "2. Bundesliga", "ita.1": "Serie A", "ita.2": "Serie B",
         "fra.1": "Ligue 1", "fra.2": "Ligue 2", "ned.1": "Eredivisie", "por.1": "Primeira Liga",
         "sco.1": "Scottish Premiership", "bel.1": "Pro League (Bélgica)", "tur.1": "Süper Lig (Turquía)",
         "gre.1": "Super League (Grecia)"}
_S = requests.Session(); _S.headers["User-Agent"] = "Mozilla/5.0"
EQ_CLAVES = {"totalShots": "sh", "shotsOnTarget": "sot", "foulsCommitted": "fc", "yellowCards": "yc", "redCards": "rc",
             "wonCorners": "co", "possessionPct": "pos", "offsides": "of", "saves": "sv"}
J_CLAVES = ["totalShots", "shotsOnTarget", "foulsCommitted", "foulsSuffered", "yellowCards", "redCards", "totalGoals", "goalAssists"]


def _get(url, intentos=3):
    for i in range(intentos):
        try:
            r = _S.get(url, timeout=30)
            if r.status_code == 200:
                return r.json()
            if r.status_code in (400, 404):
                return None
        except Exception:
            pass
        time.sleep(1 + i)
    return None


def _num(x):
    try:
        return float(x)
    except Exception:
        return 0.0


def partido_compacto(liga, ev, resumen):
    """Convierte el resumen de ESPN en un registro compacto, o None si no hay datos de equipos."""
    comp = ev["competitions"][0]; cs = {c["homeAway"]: c for c in comp["competitors"]}
    if "home" not in cs or "away" not in cs:
        return None
    rec = {"id": str(ev["id"]), "l": liga, "f": ev["date"][:10], "h": cs["home"]["team"]["displayName"], "a": cs["away"]["team"]["displayName"],
           "gh": int(_num(cs["home"].get("score"))), "ga": int(_num(cs["away"].get("score"))), "eq": {}, "j": []}
    for t in (resumen.get("boxscore") or {}).get("teams", []):
        lado = t.get("homeAway")
        if lado in ("home", "away"):
            st = {s["name"]: s.get("displayValue") for s in t.get("statistics", [])}
            rec["eq"]["h" if lado == "home" else "a"] = {v: _num(st.get(k)) for k, v in EQ_CLAVES.items() if k in st}
    if not rec["eq"]:
        return None
    for ro in resumen.get("rosters", []):
        lado = "h" if ro.get("homeAway") == "home" else "a"
        for p in ro.get("roster") or []:
            st = {s["name"]: s.get("displayValue") for s in p.get("stats", [])}
            if not (p.get("starter") or _num(st.get("appearances")) > 0):
                continue
            nombre = (p.get("athlete") or {}).get("displayName")
            if nombre:
                rec["j"].append([nombre, lado, int(bool(p.get("starter")))] + [int(_num(st.get(k))) for k in J_CLAVES])
    return rec


def _dia_liga(args):
    liga, d = args
    j = _get(f"{BASE}/{liga}/scoreboard?dates={d}")
    evs = (j or {}).get("events", [])
    logos = {}
    for e in evs:
        try:
            for c in e["competitions"][0]["competitors"]:
                t = c["team"]
                if t.get("logo") and str(t["logo"]).startswith("https://a.espncdn.com/"):
                    logos[t["displayName"]] = t["logo"]
        except Exception:
            pass
    return liga, [e for e in evs if e.get("status", {}).get("type", {}).get("completed")], logos


def _resumen(args):
    liga, ev = args
    s = _get(f"{BASE}/{liga}/summary?event={ev['id']}")
    try:
        return partido_compacto(liga, ev, s) if s else None
    except Exception:
        return None


def sincronizar(ruta, dias=3, hoy=None, max_dias_guardados=260, ligas=None, hilos=6):
    hoy = hoy or dt.date.today()
    datos = {}
    if os.path.exists(ruta):
        datos = {p["id"]: p for p in json.load(open(ruta)).get("partidos", [])}
    fechas = [(hoy - dt.timedelta(days=k)).strftime("%Y%m%d") for k in range(dias + 1)]
    tareas = [(l, d) for l in (ligas or LIGAS) for d in fechas]
    with ThreadPoolExecutor(hilos) as ex:
        dias_res = list(ex.map(_dia_liga, tareas)); logos = {}
        for _, _, lg in dias_res: logos.update(lg)
        evs = [(l, e) for l, lst, _ in dias_res for e in lst if str(e["id"]) not in datos or "of" not in (datos[str(e["id"])].get("eq", {}).get("h") or {})]
        nuevos = [r for r in ex.map(_resumen, evs) if r]
    for r in nuevos:
        datos[r["id"]] = r
    try:   # escudos (URLs publicas de ESPN), se van acumulando
        re_ = os.path.join(os.path.dirname(ruta) or ".", "escudos.json")
        viejo = json.load(open(re_, encoding="utf-8")) if os.path.exists(re_) else {}
        viejo.update(logos); json.dump(viejo, open(re_, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    except Exception:
        pass
    corte = (hoy - dt.timedelta(days=max_dias_guardados)).isoformat()
    datos = {k: v for k, v in datos.items() if v["f"] >= corte}
    os.makedirs(os.path.dirname(ruta) or ".", exist_ok=True)
    json.dump({"actualizado": dt.datetime.utcnow().isoformat(timespec="seconds") + "Z", "partidos": sorted(datos.values(), key=lambda p: (p["f"], p["id"]))},
              open(ruta, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    return len(nuevos), len(datos)


def resumen_jugadores(partidos, ultimos=20, min_pj=3):
    """Una fila por jugador con sus últimos partidos (del más viejo al más nuevo): tiros, a puerta, faltas hechas, faltas recibidas,
    amarillas, goles, titular, y fecha (MM-DD) y rival (índice en `equipos`) de cada partido."""
    ser, eqs = {}, []
    def ix(n):
        if n not in eqs:
            eqs.append(n)
        return eqs.index(n)
    for p in sorted(partidos, key=lambda x: (x["f"], x["id"])):
        for n, lado, tit, sh, sot, fc, fs, yc, rc, g, a in p["j"]:
            eq, riv = (p["h"], p["a"]) if lado == "h" else (p["a"], p["h"])
            ser.setdefault((n, eq, p["l"]), []).append([sh, sot, fc, fs, yc, g, tit, p["f"][5:], riv])
    filas = []
    for (n, eq, lg), v in ser.items():
        if len(v) < min_pj:
            continue
        v = v[-ultimos:]
        filas.append([n, eq, LIGAS.get(lg, lg)] + [[x[i] for x in v] for i in range(7)] + [[x[7] for x in v], [ix(x[8]) for x in v]])
    filas.sort(key=lambda r: (r[2], r[1], r[0]))
    return filas, eqs


def escribir_resumen(ruta_datos, ruta_resumen):
    d = json.load(open(ruta_datos)); P = d["partidos"]
    out = {"actualizado": d.get("actualizado"), "partidos": len(P), "desde": P[0]["f"] if P else None, "hasta": P[-1]["f"] if P else None,
           "cols": ["tiros", "a_puerta", "faltas_hechas", "faltas_recibidas", "amarillas", "goles", "titular", "fechas", "rivales"]}
    out["jug"], out["equipos"] = resumen_jugadores(P)
    json.dump(out, open(ruta_resumen, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    return out
