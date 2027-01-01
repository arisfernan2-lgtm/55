"""Prueba aislada: ¿los fueras de juego de un partido se pueden predecir con el historial reciente de cada equipo? (solo lectura)"""
import json, math, collections
P = [p for p in json.load(open("data/espn_futbol.json"))["partidos"] if (p["eq"].get("h") or {}).get("of") is not None and (p["eq"].get("a") or {}).get("of") is not None]
P.sort(key=lambda p: (p["f"], p["id"]))
hist = collections.defaultdict(list)   # equipo -> [(of_a_favor, of_en_contra)]
X, Y, liga_y = [], [], collections.defaultdict(list)
for p in P:
    h, a = p["h"], p["a"]; oh, oa = p["eq"]["h"]["of"], p["eq"]["a"]["of"]
    hh, ha = hist[h][-10:], hist[a][-10:]
    if len(hh) >= 5 and len(ha) >= 5:
        pred = (sum(x[0] for x in hh) / len(hh) + sum(x[1] for x in ha) / len(ha)) / 2 + (sum(x[0] for x in ha) / len(ha) + sum(x[1] for x in hh) / len(hh)) / 2
        X.append(pred); Y.append(oh + oa); liga_y[p["l"]].append(oh + oa)
    hist[h].append((oh, oa)); hist[a].append((oa, oh))
n = len(X)
out = {"partidos_con_of": len(P), "n_pred": n}
if n > 30:
    mx, my = sum(X) / n, sum(Y) / n
    cov = sum((x - mx) * (y - my) for x, y in zip(X, Y)); vx = sum((x - mx) ** 2 for x in X); vy = sum((y - my) ** 2 for y in Y)
    r = cov / math.sqrt(vx * vy); out.update({"media_total": round(my, 2), "varianza": round(vy / n, 2), "correlacion_pred_vs_real": round(r, 3), "t": round(r * math.sqrt((n - 2) / (1 - r * r)), 2)})
    for L in (3.5, 4.5, 5.5):
        a = [(x, y > L) for x, y in zip(X, Y)]; a.sort()
        t = len(a) // 3; g = lambda z: round(sum(v for _, v in z) / max(1, len(z)), 3)
        out["over_%s" % L] = {"base": g(a), "tercil_bajo": g(a[:t]), "medio": g(a[t:2 * t]), "alto": g(a[2 * t:])}
    out["media_por_liga"] = {k: round(sum(v) / len(v), 2) for k, v in liga_y.items() if len(v) >= 30}
json.dump(out, open("data/prueba_fuera_de_juego.json", "w"), ensure_ascii=False, indent=1); print(json.dumps(out, ensure_ascii=False))
