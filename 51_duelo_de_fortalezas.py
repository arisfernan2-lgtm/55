# ══════════════════════════════════════════════════════════════════════════
# CELDA 63 — DUELO DE FORTALEZAS (equipo A genera × equipo B permite) en 5 y 10 partidos
# ══════════════════════════════════════════════════════════════════════════
# Para cada partido y cada mercado (tiros a puerta, tiros, córners, tarjetas, faltas, goles):
#   fuerza a favor  = lo que el equipo produce vs la media de su liga   (últimos N partidos, cualquier sede)
#   debilidad atrás = lo que el equipo permite vs la media de su liga
#   esperado local  = media de local en la liga × (a favor del local) × (permite el visitante)   y viceversa
# Los cocientes se encogen hacia 1.00 (pocos partidos exageran). Se lee: "el local genera ×1.3 y el visitante permite ×1.3 → partido de muchos tiros".
DUELO_CFG = {"ventanas": (5, 10), "k": {5: 5, 10: 8}, "min_n": {5: 4, 10: 6}, "umbral": 1.15, "umbral_tot": 0.10, "fuerte": 0.18, "temporadas": 3}
_DUELO_STATS = [("sot", "Tiros a puerta", "HST", "AST", "sot"), ("shots", "Tiros", "HS", "AS", "shots"), ("corners", "Córners", "HC", "AC", "corners"),
                ("tarjetas", "Tarjetas", ("HY", "HR"), ("AY", "AR"), "cards"), ("faltas", "Faltas", "HF", "AF", "fouls"), ("goles", "Goles", "goals_h", "goals_a", None)]

def _dcol(dh, c):
    f = lambda x: pd.to_numeric(dh[x], errors="coerce").values.astype(float) if x in dh.columns else np.full(len(dh), np.nan)
    return sum(f(x) for x in c) if isinstance(c, tuple) else f(c)

def _duelo_tabla(dh):
    d = pd.DataFrame({"date": pd.to_datetime(dh["date"], utc=True).values, "season": (dh["season"].astype(str).values if "season" in dh.columns else np.array([""] * len(dh))),
                      "home": dh["home"].values, "away": dh["away"].values})
    for key, _, hc, ac, _p in _DUELO_STATS:
        d[key + "_h"] = _dcol(dh, hc); d[key + "_a"] = _dcol(dh, ac)
    return d.sort_values("date").reset_index(drop=True)

def _duelo_equipo(d, team, key, N, side):
    e = d[(d["home"] == team) | (d["away"] == team)].tail(N)
    es_l = (e["home"] == team).values; a, b = e[key + "_h"].values, e[key + "_a"].values
    fav = np.where(es_l, a, b); con = np.where(es_l, b, a); ok = ~np.isnan(fav) & ~np.isnan(con); n = int(ok.sum())
    if n < DUELO_CFG["min_n"][N] or not side:
        return None
    kk = DUELO_CFG["k"][N]; mf, mc = float(np.mean(fav[ok])), float(np.mean(con[ok]))
    return {"n": n, "fav": round(mf, 2), "con": round(mc, 2), "rf": round((n * mf / side + kk) / (n + kk), 3), "rc": round((n * mc / side + kk) / (n + kk), 3)}

def _duelo_linea(m, pk, op):
    o = ((m.get("perfil") or {}).get(pk) or {}) if pk else {}
    best = None
    for L, p in (o.get("lineas") or {}).items():
        q = p if op == "mas" else 1 - p
        if q >= 0.5 and (best is None or abs(q - 0.62) < abs(best[1] - 0.62)):
            best = (float(L), q)
    return {"linea": best[0], "p": round(best[1], 3), "op": "over" if op == "mas" else "under"} if best else None

def agregar_duelo(analisis, history):
    inv = {v: k for k, v in FDUK_LEAGUES.items()}; cache = {}; n_m = 0; U = DUELO_CFG["umbral"]
    for m in analisis.get("matches", []):
        c = inv.get(m["liga"])
        if not c:
            continue
        if c not in cache:
            dh = history[history["league_code"] == c]
            if len(dh) < 80:
                cache[c] = None
            else:
                d = _duelo_tabla(dh); seas = sorted(d["season"].unique(), reverse=True)[:DUELO_CFG["temporadas"]]; dd = d[d["season"].isin(seas)]
                lg = {}
                for key, *_ in _DUELO_STATS:
                    h, a = dd[key + "_h"].values, dd[key + "_a"].values
                    if (~np.isnan(h)).sum() >= 80 and (~np.isnan(a)).sum() >= 80:
                        lg[key] = {"h": float(np.nanmean(h)), "a": float(np.nanmean(a))}
                cache[c] = (dd, lg)
        if not cache[c]:
            continue
        dd, lg = cache[c]; out = {}
        for N in DUELO_CFG["ventanas"]:
            filas = []
            for key, nom, _hc, _ac, pk in _DUELO_STATS:
                L = lg.get(key)
                if not L:
                    continue
                side = (L["h"] + L["a"]) / 2.0
                A, B = _duelo_equipo(dd, m["local"], key, N, side), _duelo_equipo(dd, m["visitante"], key, N, side)
                if not A or not B:
                    continue
                eh = L["h"] * A["rf"] * B["rc"]; ea = L["a"] * B["rf"] * A["rc"]; et = eh + ea; lt = L["h"] + L["a"]; vent = et / lt - 1
                lect = []; low = nom.lower()
                for t, rf, rival, rc, e, lm in ((m["local"], A["rf"], m["visitante"], B["rc"], eh, L["h"]), (m["visitante"], B["rf"], m["local"], A["rc"], ea, L["a"])):
                    if e / lm >= U:
                        lect.append(f"{t} genera ×{rf:.2f} de {low} y {rival} permite ×{rc:.2f}: se esperan ≈{e:.1f} de {t} (media de liga {lm:.1f}).")
                    elif e / lm <= 1 / U:
                        lect.append(f"{t} produce poco ({low} ×{rf:.2f}) o {rival} permite poco (×{rc:.2f}): ≈{e:.1f} esperados (media {lm:.1f}).")
                op = "mas" if vent >= DUELO_CFG["umbral_tot"] else "menos" if vent <= -DUELO_CFG["umbral_tot"] else None
                if op:
                    lect.append(f"Partido de {'muchos' if op == 'mas' else 'pocos'} {low}: ≈{et:.1f} en total, {abs(vent)*100:.0f}% {'más' if op == 'mas' else 'menos'} que la media de la liga ({lt:.1f}).")
                filas.append({"stat": key, "nombre": nom, "n": [A["n"], B["n"]], "l": A, "v": B, "exp_l": round(eh, 2), "exp_v": round(ea, 2), "exp_t": round(et, 2), "liga_t": round(lt, 2),
                              "vent": round(vent, 3), "dir": op, "fuerte": bool(op and abs(vent) >= DUELO_CFG["fuerte"]), "lect": lect, "modelo": (_duelo_linea(m, pk, op) if op else None)})
            if filas:
                out[str(N)] = filas
        if out:
            m["duelo"] = out; n_m += 1
    print(f" ⚔️ Duelo de fortalezas: {n_m} partidos")
    return analisis

print("✅ Duelo de fortalezas listo")
