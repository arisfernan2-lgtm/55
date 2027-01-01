"""Rachas por equipo (ultimos N partidos) con linea, frecuencia de la liga y comprobacion walk-forward. Solo observacion."""
import json, collections, math

METR = [  # (clave, texto, ambito, extractor(p, lado) -> valor)
    ("gf", "goles a favor", "fav", lambda p, s: p["gh" if s == "h" else "ga"]),
    ("gt", "goles totales", "tot", lambda p, s: p["gh"] + p["ga"]),
    ("co", "córners a favor", "fav", lambda p, s: p["eq"][s].get("co")),
    ("ct", "córners totales", "tot", lambda p, s: _t(p, "co")),
    ("sot", "tiros a puerta a favor", "fav", lambda p, s: p["eq"][s].get("sot")),
    ("sh", "tiros a favor", "fav", lambda p, s: p["eq"][s].get("sh")),
    ("fc", "faltas cometidas", "fav", lambda p, s: p["eq"][s].get("fc")),
    ("yc", "tarjetas amarillas", "fav", lambda p, s: p["eq"][s].get("yc")),
    ("yt", "tarjetas totales", "tot", lambda p, s: _t(p, "yc")),
    ("of", "fueras de juego a favor", "fav", lambda p, s: p["eq"][s].get("of")),
]


def _t(p, k):
    a, b = p["eq"]["h"].get(k), p["eq"]["a"].get(k)
    return None if a is None or b is None else a + b


def _lineas(vals):
    lo, hi = int(min(vals)), int(max(vals)) + 1
    return [x + .5 for x in range(max(0, lo - 1), hi + 1)]


def _mejor(vals, umbral):
    """(lado, linea, aciertos) más exigente que cumple >= umbral de aciertos."""
    n, res = len(vals), []
    for L in _lineas(vals):
        o = sum(v > L for v in vals); u = n - o
        if o / n >= umbral: res.append(("Más de", L, o))
        if u / n >= umbral: res.append(("Menos de", L, u))
    out = {}
    for lado, L, k in res:
        if lado not in out or (lado == "Más de" and L > out[lado][1]) or (lado == "Menos de" and L < out[lado][1]):
            out[lado] = (lado, L, k)
    return list(out.values())


def construir(ruta, N=10, umbral=.9, max_base=.8, por_equipo=4):
    P = sorted(json.load(open(ruta, encoding="utf-8")).get("partidos", []), key=lambda p: (p["f"], p["id"]))
    serie = collections.defaultdict(list)  # (equipo, clave) -> [valor]
    liga_eq, liga_v = {}, collections.defaultdict(list)                     # (liga, clave) -> valores
    ok = real = base = 0
    for p in P:
        for s, eq in (("h", p["h"]), ("a", p["a"])):
            liga_eq[eq] = p["l"]
            for k, _, _, f in METR:
                try: v = f(p, s)
                except Exception: v = None
                if v is None: continue
                ser = serie[(eq, k)]
                if len(ser) >= N:   # comprobacion walk-forward: racha previa -> siguiente partido
                    prev = ser[-N:]; lv = liga_v[(p["l"], k)]
                    for lado, L, hits in _mejor(prev, umbral):
                        if len(lv) < 200: continue
                        b = sum((x > L) if lado == "Más de" else (x < L) for x in lv) / len(lv)
                        if b > max_base: continue
                        ok += 1; real += (v > L) if lado == "Más de" else (v < L); base += b
                ser.append(v); liga_v[(p["l"], k)].append(v)
    filas = []
    por = collections.defaultdict(list)
    for (eq, k), ser in serie.items():
        if len(ser) < N: continue
        prev = ser[-N:]; lv = liga_v[(liga_eq[eq], k)]
        txt = next(m[1] for m in METR if m[0] == k)
        for lado, L, hits in _mejor(prev, umbral):
            b = sum((x > L) if lado == "Más de" else (x < L) for x in lv) / len(lv)
            if b <= max_base:
                por[eq].append([eq, liga_eq[eq], txt, lado, L, hits, N, round(sum(prev) / N, 2), round(b, 2)])
    for eq, v in por.items():
        v.sort(key=lambda r: (-r[5], r[8]))
        filas += v[:por_equipo]
    try:
        from espn_futbol import LIGAS
        for r in filas: r[1] = LIGAS.get(r[1], r[1])
    except Exception: pass
    return {"N": N, "filas": filas, "equipos": sorted(liga_eq), "backtest": {"n": ok, "real": round(real / ok, 3) if ok else None, "base": round(base / ok, 3) if ok else None}}
