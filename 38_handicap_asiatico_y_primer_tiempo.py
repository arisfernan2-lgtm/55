# ═══════════════════════════════════════════════════════════
# CELDA 53 — HÁNDICAP ASIÁTICO Y PRIMER TIEMPO (motor)
# ═══════════════════════════════════════════════════════════
# · Hándicap asiático: sale de la MISMA matriz de marcadores del partido (exacta). Líneas enteras devuelven la apuesta si empatas el
#   hándicap; las de cuarto (±0.25, ±0.75…) reparten la apuesta mitad en cada línea vecina.
# · Primer tiempo (goles, resultado al descanso, ambos marcan, hándicap 1T, mitad con más goles): los goles al descanso SÍ están en
#   football-data (HTHG/HTAG). Se estima qué fracción de los goles de cada liga cae en el 1T (local y visitante por separado).
# · Corners, tarjetas, tiros y faltas del 1T: football-data NO los trae por mitad. Se usa una proporción típica del total (editable en
#   HT_CFG["frac_conteo"]) y se marcan como ESTIMACIÓN. No se pueden liquidar ni medir hasta tener datos por mitad.
from scipy.stats import poisson

HT_CFG = {"dias": 1100, "min_partidos": 400,
          "frac_conteo": {"corners": 0.45, "cards": 0.42, "sot": 0.45, "shots": 0.46, "fouls": 0.47},
          "lineas": {"corners": [3.5, 4.5, 5.5], "cards": [1.5, 2.5], "sot": [3.5, 4.5], "shots": [10.5, 11.5, 12.5], "fouls": [10.5, 11.5, 12.5]},
          "lineas_eq": {"corners": [1.5, 2.5, 3.5], "cards": [0.5, 1.5], "sot": [1.5, 2.5]},
          "ah_min": 0.10, "ah_max": 0.90}

def _ah_split(h):
    return [h] if (round(h * 4) % 2 == 0) else [h - 0.25, h + 0.25]

def ah_probs(M, h):
    """Local con hándicap h sobre la matriz M (11×11). Devuelve (gana, devuelve, pierde) efectivas.
    En líneas de cuarto se promedian las dos mitades: una 'media victoria' cuenta la mitad en 'gana' y la mitad en 'devuelve'."""
    n = M.shape[0]; d = np.arange(n)[:, None] - np.arange(n)[None, :]
    pw = pp = pl = 0.0; sp = _ah_split(h)
    for s in sp:
        r = d + s
        pw += float(M[r > 1e-9].sum()); pl += float(M[r < -1e-9].sum()); pp += float(M[np.abs(r) <= 1e-9].sum())
    k = len(sp)
    return pw / k, pp / k, pl / k

def ah_tabla(M, lineas=None):
    """Tabla de hándicap asiático: por cada línea del LOCAL, probabilidades de ganar/devolver/perder y cuota justa de local y visitante."""
    lineas = lineas if lineas is not None else [x / 4 for x in range(-10, 11)]
    filas = []
    for h in lineas:
        pw, pp, pl = ah_probs(M, h)
        if pw <= 1e-6 or pl <= 1e-6:
            continue
        filas.append({"h": h, "pw": round(pw, 4), "pp": round(pp, 4), "pl": round(pl, 4),
                      "cuota_l": round(1 + pl / pw, 3), "cuota_v": round(1 + pw / pl, 3)})
    util = [f for f in filas if HT_CFG["ah_min"] <= f["pw"] / max(f["pw"] + f["pl"], 1e-9) <= HT_CFG["ah_max"]] or filas
    if util:
        p = min(util, key=lambda f: abs(f["pw"] - f["pl"]))["h"]
        for f in util:
            f["principal"] = bool(f["h"] == p)
    return util

def ht_fracciones(hist: pd.DataFrame) -> dict:
    """Fracción de los goles de cada liga que cae en el primer tiempo, para local y visitante (últimos HT_CFG['dias'] días)."""
    out = {}
    if "HTHG" not in hist.columns or "HTAG" not in hist.columns:
        return {"_global": {"fh": 0.44, "fa": 0.44, "n": 0}}
    d = hist[hist["date"] >= hist["date"].max() - pd.Timedelta(days=HT_CFG["dias"])].dropna(subset=["HTHG", "HTAG"])
    def fr(g):
        return {"fh": float(g["HTHG"].sum() / max(g["goals_h"].sum(), 1)), "fa": float(g["HTAG"].sum() / max(g["goals_a"].sum(), 1)), "n": int(len(g))}
    if len(d) >= HT_CFG["min_partidos"]:
        out["_global"] = fr(d)
    else:
        out["_global"] = {"fh": 0.44, "fa": 0.44, "n": int(len(d))}
    for lg, g in d.groupby("league_code"):
        out[lg] = fr(g) if len(g) >= HT_CFG["min_partidos"] else out["_global"]
    return out

def _p_tot(lam, line):
    return float(1 - poisson.cdf(np.floor(line), lam))

def _mitad_mas_goles(l1, l2):
    k = np.arange(0, 16); p1 = poisson.pmf(k, l1); p2 = poisson.pmf(k, l2)
    J = p1[:, None] * p2[None, :]
    a = float(np.tril(J, -1).sum()); b = float(np.triu(J, 1).sum()); e = float(np.trace(J))
    s = a + b + e
    return {"1T": round(a / s, 4), "empate": round(e / s, 4), "2T": round(b / s, 4)}   # tril: i>j → más goles en el 1T

def ht_bloque(lh, la, fr, perfil=None, rho=0.0) -> dict:
    """Todo el primer/segundo tiempo de un partido a partir de sus lambdas de 90 minutos."""
    fh, fa = fr["fh"], fr["fa"]
    l1h, l1a = lh * fh, la * fa; l2h, l2a = lh - l1h, la - l1a
    M1 = score_matrices([l1h], [l1a], rho)[0]; P = market_probs(M1[None])
    pk = lambda k: round(float(P[k][0]), 4)
    out = {"fh": round(fh, 3), "fa": round(fa, 3), "lambda_1t_local": round(l1h, 3), "lambda_1t_visit": round(l1a, 3), "n_liga": fr.get("n", 0),
           "prob": {"local": pk("L"), "empate": pk("X"), "visitante": pk("V"), "x1": pk("1X"), "x2": pk("X2"), "d12": pk("12"),
                    "o05": pk("O05"), "o15": pk("O15"), "o25": pk("O25"), "btts": pk("BTTS")},
           "ah": ah_tabla(M1, [x / 4 for x in range(-6, 7)]),
           "mitad_mas_goles": _mitad_mas_goles(l1h + l1a, l2h + l2a),
           "goles_2t": {"o05": round(_p_tot(l2h + l2a, 0.5), 4), "o15": round(_p_tot(l2h + l2a, 1.5), 4), "o25": round(_p_tot(l2h + l2a, 2.5), 4),
                        "esperado": round(l2h + l2a, 2)}}
    if perfil:
        cont = {}
        for s, o in perfil.items():
            fr_s = HT_CFG["frac_conteo"].get(s)
            if fr_s is None or s not in PERFIL_CFG["disp"]:
                continue
            k = PERFIL_CFG["disp"][s]; mu = o["esperado_total"] * fr_s; eh, ea = o["esperado_local"] * fr_s, o["esperado_visit"] * fr_s
            c = {"nombre": o["nombre"], "frac": fr_s, "esperado_total": round(mu, 2), "esperado_local": round(eh, 2), "esperado_visit": round(ea, 2), "estimado": True,
                 "lineas": {str(L): round(_p_over(mu, k, L), 4) for L in HT_CFG["lineas"].get(s, [])}}
            if s in HT_CFG["lineas_eq"]:
                c["lineas_local"] = {str(L): round(_p_over(eh, k / 2, L), 4) for L in HT_CFG["lineas_eq"][s]}
                c["lineas_visit"] = {str(L): round(_p_over(ea, k / 2, L), 4) for L in HT_CFG["lineas_eq"][s]}
            cont[s] = c
        out["conteos"] = cont
    return out

print("✅ Hándicap asiático y primer tiempo: motor listo")
