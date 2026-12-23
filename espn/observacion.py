"""Candidatos de jugador 'en observación': regla fija, registro diario y cierre automático con datos de ESPN.
NO son consejos del sistema ni entran a su registro; sirven para medir si la racha reciente predice el siguiente partido."""
import json, os, datetime as dt
import espn_futbol as E

REGLA = {"min_pj": 8, "min_titular": 7, "ult10": 0.70, "ult5": 0.80,
         "lineas": [["sh", 2], ["sot", 1], ["fc", 2], ["yc", 1]]}
NOM = {"sh": "Tiros", "sot": "Tiros a puerta", "fc": "Faltas cometidas", "yc": "Amarillas"}
IX = {"sh": 0, "sot": 1, "fc": 2, "fs": 3, "yc": 4, "g": 5}   # columnas de resumen_jugadores (offset 3)


def tasa_base(partidos):
    """Entre los titulares, proporción de partidos en que se cumple cada línea (referencia para comparar)."""
    c = {}
    for p in partidos:
        for n, lado, tit, sh, sot, fc, fs, yc, rc, g, a in p["j"]:
            if not tit:
                continue
            v = {"sh": sh, "sot": sot, "fc": fc, "yc": yc}
            for m, u in REGLA["lineas"]:
                k = f"{m}{u}"; t = c.setdefault(k, [0, 0]); t[1] += 1; t[0] += v[m] >= u
    return {k: round(a / b, 4) for k, (a, b) in c.items() if b}


def candidatos(resumen_filas, equipos_hoy):
    """equipos_hoy: {equipo: (evento_id, fecha, partido, liga)}. Devuelve registros nuevos que cumplen la regla."""
    out = []
    for fila in resumen_filas:
        n, eq, lg = fila[0], fila[1], fila[2]
        if eq not in equipos_hoy:
            continue
        v = {m: fila[3 + IX[m]][-10:] for m in IX}; pj = len(v["sh"]); tit = fila[9][-10:]
        if pj < REGLA["min_pj"] or sum(tit) < REGLA["min_titular"]:
            continue
        for m, u in REGLA["lineas"]:
            s = v[m]; ok10 = sum(x >= u for x in s) / pj; s5 = s[-5:]; ok5 = sum(x >= u for x in s5) / len(s5)
            if ok10 >= REGLA["ult10"] and ok5 >= REGLA["ult5"]:
                ev, f, part, liga = equipos_hoy[eq]
                out.append({"id": f"{ev}|{n}|{m}{u}", "ev": ev, "fecha": f, "partido": part, "liga": liga, "jugador": n, "equipo": eq,
                            "met": m, "u": u, "k10": f"{sum(x >= u for x in s)}/{pj}", "k5": f"{sum(x >= u for x in s5)}/{len(s5)}", "r": None})
    return out


def proximos(hoy=None, dias=1, ligas=None):
    """Partidos aún no empezados de hoy y mañana (según ESPN): {equipo: (id, fecha, 'A vs B', liga)}."""
    hoy = hoy or dt.date.today(); res = {}
    for lg in (ligas or E.LIGAS):
        for k in range(dias + 1):
            d = (hoy + dt.timedelta(days=k)).strftime("%Y%m%d")
            j = E._get(f"{E.BASE}/{lg}/scoreboard?dates={d}")
            for e in (j or {}).get("events", []):
                if e.get("status", {}).get("type", {}).get("state") != "pre":
                    continue
                cs = {c["homeAway"]: c["team"]["displayName"] for c in e["competitions"][0]["competitors"]}
                if len(cs) == 2:
                    info = (str(e["id"]), e["date"][:10], f"{cs['home']} vs {cs['away']}", E.LIGAS[lg])
                    res[cs["home"]] = info; res[cs["away"]] = info
    return res


def cerrar(registros, partidos):
    """Marca 1/0 con el resultado real; 'nj' si el jugador no jugó el partido (no cuenta como fallo)."""
    por_ev = {p["id"]: p for p in partidos}
    for r in registros:
        if r["r"] is not None or r["ev"] not in por_ev:
            continue
        p = por_ev[r["ev"]]; fila = next((j for j in p["j"] if j[0] == r["jugador"]), None)
        if fila is None:
            r["r"] = "nj"; continue
        val = {"sh": fila[3], "sot": fila[4], "fc": fila[5], "yc": fila[7]}[r["met"]]
        r["r"] = int(val >= r["u"]); r["val"] = val
    return registros


def resumen(registros, base):
    cer = [r for r in registros if r["r"] in (0, 1)]; nj = [r for r in registros if r["r"] == "nj"]
    pend = [r for r in registros if r["r"] is None]; pm = []
    for m, u in REGLA["lineas"]:
        g = [r for r in cer if r["met"] == m and r["u"] == u]
        if g or any(r["met"] == m and r["u"] == u for r in registros):
            pm.append({"met": NOM[m], "u": u, "n": len(g), "acierto": round(sum(r["r"] for r in g) / len(g), 4) if g else None, "base": base.get(f"{m}{u}")})
    lim = (dt.date.today() - dt.timedelta(days=10)).isoformat()
    lista = sorted([r for r in registros if r["r"] is None or r["fecha"] >= lim], key=lambda r: (r["fecha"], r["partido"], r["jugador"]), reverse=True)[:300]
    return {"regla": REGLA, "total": len(registros), "cerrados": len(cer), "aciertos": sum(r["r"] for r in cer), "no_jugo": len(nj), "pendientes": len(pend),
            "por_linea": pm, "base": base, "lista": lista, "desde": min((r["fecha"] for r in registros), default=None)}


def actualizar(ruta_datos, ruta_obs, ruta_resumen, hoy=None):
    P = json.load(open(ruta_datos))["partidos"]; filas = json.load(open(ruta_datos.replace("espn_futbol", "espn_resumen")))["jug"]
    regs = json.load(open(ruta_obs))["registros"] if os.path.exists(ruta_obs) else []
    ids = {r["id"] for r in regs}
    regs += [c for c in candidatos(filas, proximos(hoy)) if c["id"] not in ids]
    cerrar(regs, P)
    json.dump({"registros": regs}, open(ruta_obs, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    out = resumen(regs, tasa_base(P)); json.dump(out, open(ruta_resumen, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    return out
