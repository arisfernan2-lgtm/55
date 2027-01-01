"""Tabla de fueras de juego por equipo (ultimos 10 partidos) + calibracion walk-forward para el panel. Solo observacion."""
import json, collections


def construir(ruta_datos, ventana=10, min_pj=5):
    P = [p for p in json.load(open(ruta_datos, encoding="utf-8")).get("partidos", [])
         if (p["eq"].get("h") or {}).get("of") is not None and (p["eq"].get("a") or {}).get("of") is not None]
    P.sort(key=lambda p: (p["f"], p["id"]))
    hist, liga = collections.defaultdict(list), {}
    X, Y = [], []
    for p in P:
        h, a = p["h"], p["a"]; oh, oa = p["eq"]["h"]["of"], p["eq"]["a"]["of"]
        liga[h] = liga[a] = p["l"]
        hh, ha = hist[h][-ventana:], hist[a][-ventana:]
        if len(hh) >= min_pj and len(ha) >= min_pj:
            m = lambda z, i: sum(x[i] for x in z) / len(z)
            X.append((m(hh, 0) + m(ha, 1)) / 2 + (m(ha, 0) + m(hh, 1)) / 2); Y.append(oh + oa)
        hist[h].append((oh, oa)); hist[a].append((oa, oh))
    n = len(X)
    if n < 100:
        return None
    mx, my = sum(X) / n, sum(Y) / n
    vx = sum((x - mx) ** 2 for x in X) / n; vy = sum((y - my) ** 2 for y in Y) / n
    cov = sum((x - mx) * (y - my) for x, y in zip(X, Y)) / n
    slope = max(0.3, min(1.2, cov / vx)) if vx > 0 else 0.5
    eq = {}
    for t, v in hist.items():
        v = v[-ventana:]
        if len(v) >= min_pj:
            eq[t] = [liga[t], round(sum(x[0] for x in v) / len(v), 2), round(sum(x[1] for x in v) / len(v), 2), len(v)]
    return {"n": n, "media_pred": round(mx, 3), "media": round(my, 3), "slope": round(slope, 3), "phi": round(max(1.05, vy / my), 3), "equipos": eq}
