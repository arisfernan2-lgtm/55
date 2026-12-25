"""Estadísticas por jugador de la NBA (ESPN) para el panel: historial, gráfica, backtest y 'racha en observación'.
Solo información: el modelo de partidos NBA no usa estos datos."""
import os, statistics, datetime as dt
from concurrent.futures import ThreadPoolExecutor
import nba_core as N

METS = ["pts", "reb", "ast", "tpm", "pra", "stl", "blk"]
NOM = {"pts": "Puntos", "reb": "Rebotes", "ast": "Asistencias", "tpm": "Triples", "pra": "Pts+Reb+Ast", "stl": "Robos", "blk": "Tapones"}
REGLA = {"min_prev": 10, "ult10": 0.70, "ult5": 0.80, "min_prom": 20.0, "mets": ["pts", "reb", "ast", "tpm", "pra"]}


def _n(x):
    try:
        return int(float(x))
    except Exception:
        return 0


def parse_resumen(partido, s):
    """Resumen ESPN -> registro compacto con los jugadores que jugaron (minutos > 0)."""
    rec = {"id": partido["id"], "f": partido["fecha"][:10], "h": partido["local"], "a": partido["visita"], "j": []}
    for t in (s.get("boxscore") or {}).get("players", []):
        eq = N.nombre((t.get("team") or {}).get("displayName", "")); lado = "h" if eq == partido["local"] else "a"
        for g in t.get("statistics", []):
            keys = g.get("keys") or g.get("names") or []
            for a in g.get("athletes", []):
                st = a.get("stats") or []
                if a.get("didNotPlay") or len(st) != len(keys):
                    continue
                d = dict(zip(keys, st)); mi = _n(d.get("minutes"))
                if mi <= 0:
                    continue
                tpm = _n(str(d.get("threePointFieldGoalsMade-threePointFieldGoalsAttempted", "0-0")).split("-")[0])
                pts, reb, ast = _n(d.get("points")), _n(d.get("rebounds")), _n(d.get("assists"))
                rec["j"].append([(a.get("athlete") or {}).get("displayName", "?"), lado, int(bool(a.get("starter"))), mi, pts, reb, ast, tpm, _n(d.get("steals")), _n(d.get("blocks")), _n(d.get("turnovers"))])
    return rec if rec["j"] else None


def sincronizar(ruta, partidos, desde="2026-10-01", hilos=6, get=N._get):
    datos = {p["id"]: p for p in N.cargar_json(ruta, {"partidos": []})["partidos"]}
    pend = [p for p in partidos if p["final"] and p["fecha"][:10] >= desde and p["id"] not in datos]

    def uno(p):
        s = get(f"{N.ESPN}/summary?event={p['id']}")
        try:
            return parse_resumen(p, s) if s else None
        except Exception:
            return None
    with ThreadPoolExecutor(hilos) as ex:
        nuevos = [r for r in ex.map(uno, pend) if r]
    for r in nuevos:
        datos[r["id"]] = r
    N.guardar_json(ruta, {"partidos": sorted(datos.values(), key=lambda p: (p["f"], p["id"]))})
    return len(nuevos), len(datos)


def series(partidos):
    """{(jugador, equipo): [fila por partido, cronológico]} con fila = dict de métricas + contexto."""
    out = {}
    for p in sorted(partidos, key=lambda x: (x["f"], x["id"])):
        for n, lado, tit, mi, pts, reb, ast, tpm, stl, blk, tov in p["j"]:
            eq, riv = (p["h"], p["a"]) if lado == "h" else (p["a"], p["h"])
            out.setdefault((n, eq), []).append({"min": mi, "pts": pts, "reb": reb, "ast": ast, "tpm": tpm, "pra": pts + reb + ast, "stl": stl, "blk": blk,
                                                "tit": tit, "f": p["f"][5:], "riv": riv, "loc": "L" if lado == "h" else "V", "id": p["id"]})
    return out


def linea(prev):
    """Línea tipo casa: mediana de los últimos 20 partidos, redondeada a x.5 (se supera con valor > línea)."""
    return int(statistics.median(prev[-20:])) + 0.5


def cumple_racha(prev_vals, prev_min):
    """Regla fija de racha: sobre la línea en >=70% de los últimos 10 y >=80% de los últimos 5, con >=20 min promedio."""
    if len(prev_vals) < REGLA["min_prev"] or sum(prev_min[-10:]) / len(prev_min[-10:]) < REGLA["min_prom"]:
        return None
    L = linea(prev_vals); u10, u5 = prev_vals[-10:], prev_vals[-5:]
    o10, o5 = sum(x > L for x in u10), sum(x > L for x in u5)
    if o10 / len(u10) >= REGLA["ult10"] and o5 / len(u5) >= REGLA["ult5"]:
        return L, f"{o10}/{len(u10)}", f"{o5}/{len(u5)}"
    return None


def backtest(ser):
    """Recorre la temporada sin ver el futuro: para cada partido de cada jugador, ¿pasó la línea? (base) y ¿si además cumplía la racha?"""
    res = {m: {"base_n": 0, "base_ok": 0, "racha_n": 0, "racha_ok": 0} for m in REGLA["mets"]}
    for filas in ser.values():
        for i in range(REGLA["min_prev"], len(filas)):
            mins = [f["min"] for f in filas[:i]]
            if sum(mins[-10:]) / 10 < REGLA["min_prom"]:
                continue
            for m in REGLA["mets"]:
                vals = [f[m] for f in filas[:i]]; L = linea(vals); hit = filas[i][m] > L; r = res[m]
                r["base_n"] += 1; r["base_ok"] += hit
                if cumple_racha(vals, mins):
                    r["racha_n"] += 1; r["racha_ok"] += hit
    return [{"met": NOM[m], "base_n": r["base_n"], "base": round(r["base_ok"] / r["base_n"], 4) if r["base_n"] else None,
             "racha_n": r["racha_n"], "racha": round(r["racha_ok"] / r["racha_n"], 4) if r["racha_n"] else None} for m, r in res.items()]


def resumen_filas(ser, ultimos=20, min_pj=5):
    eqs, filas = [], []
    for (n, eq), v in ser.items():
        v = v[-ultimos:]
        if len(v) < min_pj or sum(x["min"] for x in v) / len(v) < 8:
            continue
        for r in {x["riv"] for x in v}:
            if r not in eqs:
                eqs.append(r)
        filas.append([n, eq, [x["min"] for x in v]] + [[x[m] for x in v] for m in METS] + [[x["tit"] for x in v], [x["f"] for x in v], [eqs.index(x["riv"]) for x in v], [x["loc"] for x in v]])
    filas.sort(key=lambda r: (r[1], r[0]))
    return filas, eqs


def candidatos(ser, juegan, fuera=None):
    """juegan: {equipo: (id_partido, fecha, 'V @ L')}; fuera: {equipo: {jugadores 'Out'}}."""
    out = []
    for (n, eq), filas in ser.items():
        if eq not in juegan or n in (fuera or {}).get(eq, ()):
            continue
        mins = [f["min"] for f in filas]
        for m in REGLA["mets"]:
            c = cumple_racha([f[m] for f in filas], mins)
            if c:
                ev, fecha, part = juegan[eq]
                out.append({"id": f"{ev}|{n}|{m}", "ev": ev, "fecha": fecha, "partido": part, "jugador": n, "equipo": eq, "met": m, "L": c[0], "k10": c[1], "k5": c[2],
                            "min": round(sum(mins[-10:]) / 10, 1), "r": None})
    return out


def cerrar(regs, partidos):
    por = {p["id"]: p for p in partidos}
    for r in regs:
        if r["r"] is not None or r["ev"] not in por:
            continue
        fila = next((j for j in por[r["ev"]]["j"] if j[0] == r["jugador"]), None)
        if fila is None:
            r["r"] = "nj"; continue
        v = {"pts": fila[4], "reb": fila[5], "ast": fila[6], "tpm": fila[7], "pra": fila[4] + fila[5] + fila[6]}[r["met"]]
        r["r"] = int(v > r["L"]); r["val"] = v
    return regs


def resumen_obs(regs, bt):
    cer = [r for r in regs if r["r"] in (0, 1)]
    pm = []
    for b in bt:
        g = [r for r in cer if NOM[r["met"]] == b["met"]]
        pm.append({**b, "vivo_n": len(g), "vivo": round(sum(r["r"] for r in g) / len(g), 4) if g else None})
    lim = (dt.date.today() - dt.timedelta(days=7)).isoformat()
    lista = sorted([r for r in regs if r["r"] is None or r["fecha"] >= lim], key=lambda r: (r["fecha"], r["partido"], r["jugador"]), reverse=True)[:200]
    return {"regla": REGLA, "total": len(regs), "cerrados": len(cer), "aciertos": sum(r["r"] for r in cer), "no_jugo": sum(r["r"] == "nj" for r in regs),
            "pendientes": sum(r["r"] is None for r in regs), "por_met": pm, "lista": lista}


def actualizar(datos_dir, partidos, lesiones, ahora, get=N._get):
    D = lambda n: os.path.join(datos_dir, n)
    n_nuevos, tot = sincronizar(D("jugadores_partidos.json"), partidos, get=get)
    P = N.cargar_json(D("jugadores_partidos.json"), {"partidos": []})["partidos"]; ser = series(P)
    hoy = ahora.date(); juegan = {}
    for p in partidos:
        if p["final"]:
            continue
        ini = dt.datetime.fromisoformat(p["fecha"].replace("Z", "+00:00"))
        if ahora < ini <= ahora + dt.timedelta(hours=30):
            info = (p["id"], ini.date().isoformat(), f"{p['visita']} @ {p['local']}"); juegan[p["local"]] = info; juegan[p["visita"]] = info
    fuera = {e: {x["jugador"] for x in L if x.get("estado") == "Out"} for e, L in (lesiones or {}).items()}
    regs = N.cargar_json(D("jugadores_obs.json"), []); ids = {r["id"] for r in regs}
    regs += [c for c in candidatos(ser, juegan, fuera) if c["id"] not in ids]; cerrar(regs, P); N.guardar_json(D("jugadores_obs.json"), regs)
    bt = backtest(ser); filas, eqs = resumen_filas(ser)
    return {"filas": filas, "equipos": eqs, "mets": METS, "nombres": NOM, "desde": P[0]["f"] if P else None, "partidos": len(P), "obs": resumen_obs(regs, bt)}
