# ══════════════════════════════════════════════════════════════════════════
# CELDA 62 — TENDENCIAS DE LIGA Y DE EQUIPO → CONSEJOS CON SEÑALES ALINEADAS
# ══════════════════════════════════════════════════════════════════════════
# 1) Liga: ¿qué líneas (goles, ambos marcan, córners, tarjetas, tiros a puerta) se cumplen de forma repetida? Se exige muestra grande,
#    diferencia estadística (z≥2.58) y el mismo sentido en cada temporada. Además se prueba la persistencia: lo detectado con las
#    temporadas anteriores, ¿siguió pasando en la última? (si no persiste, es azar).
# 2) Equipo: tasa de sus últimos partidos encogida hacia la de su liga (para no dejarse llevar por 3 partidos) y perfil a favor/en contra
#    (¿remata mucho a puerta? ¿permite muchos?).
# 3) Partido: solo se crea un consejo cuando se alinean señales independientes (liga + equipo local + equipo visitante + modelo del partido).
#    Se registra como cualquier otro consejo, así el seguimiento te dirá si esta familia ("Tendencias") se cumple o no.
TEND_CFG = {"temporadas": 3, "min_liga": 120, "z_liga": 2.58, "z_pre": 1.96, "fdr": 0.10, "tasa_min": 0.56, "n_temp_min": 40, "k_equipo": 10, "ventana": 15, "min_equipo": 8,
            "lado_min": 0.58, "p_min": 0.60, "p_max": 0.83, "ratio_min": 1.10, "k_ratio": 8, "max_por_partido": 3}
_TEND_SERIES = [("goles", "goles", "Goles", [1.5, 2.5, 3.5]), ("btts", "btts", "Ambos marcan", [0.5]),
                ("corners", "corners", "Corners", [8.5, 9.5, 10.5, 11.5]), ("tarjetas", "tarjetas", "Tarjetas", [3.5, 4.5, 5.5]),
                ("sot", "sot", "Tiros a puerta", [7.5, 8.5, 9.5])]
_PERFIL_KEY = {"corners": "corners", "tarjetas": "cards", "sot": "sot"}

def _tend_tabla(dh):
    num = lambda c: pd.to_numeric(dh[c], errors="coerce").values.astype(float) if c in dh.columns else np.full(len(dh), np.nan)
    d = pd.DataFrame({"date": pd.to_datetime(dh["date"], utc=True).values, "season": (dh["season"].astype(str).values if "season" in dh.columns else np.array([""] * len(dh))),
                      "home": dh["home"].values, "away": dh["away"].values})
    d["gh"], d["ga"] = num("goals_h"), num("goals_a")
    d["ch"], d["ca"] = num("HC"), num("AC")
    d["th"], d["ta"] = num("HY") + num("HR"), num("AY") + num("AR")
    d["sh"], d["sa"] = num("HST"), num("AST")
    return d.sort_values("date").reset_index(drop=True)

_LADOS = {"goles": ("gh", "ga"), "corners": ("ch", "ca"), "tarjetas": ("th", "ta"), "sot": ("sh", "sa")}

def _tend_tot(d, key):
    if key == "btts":
        v = np.where(np.isnan(d["gh"].values) | np.isnan(d["ga"].values), np.nan, ((d["gh"].values > 0) & (d["ga"].values > 0)).astype(float)); return v
    a, b = _LADOS[key]
    return d[a].values + d[b].values

def _tend_etq(key, nom, L, op):
    if key == "btts":
        return "Ambos marcan" if op == "over" else "Ambos NO marcan"
    if key == "goles":
        return f"{'Más' if op == 'over' else 'Menos'} de {L:g} goles"
    return f"{nom}: {'más' if op == 'over' else 'menos'} de {L:g} (total)"

def _tend_item(vals, seas, L, key, nom, z_min):
    ok = ~np.isnan(vals); n = int(ok.sum())
    if n < TEND_CFG["min_liga"]:
        return None
    po = float((vals[ok] > L).mean()); side = "over" if po >= 0.5 else "under"; r = po if side == "over" else 1 - po
    z = (r - 0.5) / np.sqrt(0.25 / n)
    if z < z_min or r < TEND_CFG["tasa_min"]:
        return None
    por = []
    for s in sorted(set(seas[ok]), reverse=True):
        m = ok & (seas == s)
        if m.sum() >= TEND_CFG["n_temp_min"]:
            ps = float((vals[m] > L).mean()); por.append((s, round(ps if side == "over" else 1 - ps, 3), int(m.sum())))
    if len(por) < 2 or any(x[1] < 0.52 for x in por):
        return None
    return {"clave": key, "nombre": nom, "linea": L, "op": side, "tasa": round(r, 3), "n": n, "z": round(float(z), 2), "temp": por, "etq": _tend_etq(key, nom, L, side)}

def _tend_liga(d):
    seas = sorted(d["season"].unique(), reverse=True)[:TEND_CFG["temporadas"]]
    d = d[d["season"].isin(seas)]; items, medias = [], {}; ntests = 0
    for key, stat, nom, lines in _TEND_SERIES:
        v = _tend_tot(d, key)
        if (~np.isnan(v)).sum() >= TEND_CFG["min_liga"]:
            medias[key] = round(float(np.nanmean(v)), 2)
        for L in lines:
            if (~np.isnan(v)).sum() >= TEND_CFG["min_liga"]:
                ntests += 1                                  # cada (serie, línea) con datos suficientes es una prueba más
            it = _tend_item(v, d["season"].values, L, key, nom, TEND_CFG["z_pre"])   # prefiltro; la decisión final la toma el FDR global
            if it:
                items.append(it)
    items.sort(key=lambda x: -x["z"])
    return {"items": items, "medias": medias, "n": len(d), "temporadas": seas, "ntests": ntests}


def _tend_fdr(ligas):
    """Benjamini-Hochberg sobre TODAS las pruebas de todas las ligas: al probar cientos de tendencias, algunas salen 'fuertes' solo por azar.
    Solo se conservan las que resisten ese filtro (q = TEND_CFG['fdr'])."""
    from math import erfc, sqrt
    m = sum(r.get("ntests", 0) for r in ligas.values())
    cand = sorted(((erfc(it["z"] / sqrt(2)), c, it) for c, r in ligas.items() for it in r["items"]), key=lambda x: x[0])
    kmax = 0
    for i, (pv, _, _) in enumerate(cand, 1):
        if pv <= TEND_CFG["fdr"] * i / max(m, 1):
            kmax = i
    keep = {id(x[2]) for x in cand[:kmax]}
    for r in ligas.values():
        r["items"] = [it for it in r["items"] if id(it) in keep]
    return {"pruebas": m, "candidatas": len(cand), "pasan": kmax, "q": TEND_CFG["fdr"]}

def _tend_persistencia(tablas):
    """Detecta con las temporadas anteriores y mide en la última: ¿se mantuvo la tendencia?"""
    tot = mant = 0; tasas = []
    for d in tablas.values():
        seas = sorted(d["season"].unique(), reverse=True)
        if len(seas) < 3:
            continue
        ult, ant = seas[0], seas[1:TEND_CFG["temporadas"]]
        dtr, dte = d[d["season"].isin(ant)], d[d["season"] == ult]
        for key, stat, nom, lines in _TEND_SERIES:
            vtr, vte = _tend_tot(dtr, key), _tend_tot(dte, key)
            for L in lines:
                it = _tend_item(vtr, dtr["season"].values, L, key, nom, TEND_CFG["z_liga"])
                ok = ~np.isnan(vte)
                if not it or ok.sum() < 40:
                    continue
                po = float((vte[ok] > L).mean()); r = po if it["op"] == "over" else 1 - po
                tot += 1; mant += int(r > 0.5); tasas.append(r)
    if not tot:
        return None
    return {"n": tot, "mantienen_pct": round(100 * mant / tot), "tasa_media_ultima": round(float(np.mean(tasas)), 3)}

def _tend_equipo(d, team, lig):
    """Tasas encogidas hacia la liga y perfil a favor/en contra de un equipo (últimos partidos, cualquier sede)."""
    e = d[(d["home"] == team) | (d["away"] == team)].tail(TEND_CFG["ventana"]); n_e = len(e); out = {"equipo": team, "n": n_e, "lineas": {}, "perfil": {}}
    if n_e < TEND_CFG["min_equipo"]:
        return out
    k = TEND_CFG["k_equipo"]; kr = TEND_CFG["k_ratio"]
    for key, stat, nom, lines in _TEND_SERIES:
        v = _tend_tot(e, key); ok = ~np.isnan(v)
        if ok.sum() >= TEND_CFG["min_equipo"]:
            for L in lines:
                pl = (lig.get("tasas") or {}).get((key, L))
                if pl is None:
                    continue
                h = int((v[ok] > L).sum()); nn = int(ok.sum())
                out["lineas"][(key, L)] = {"p": (h + k * pl) / (nn + k), "h": h, "n": nn}
        if key in _LADOS:
            a, b = _LADOS[key]; es_l = (e["home"] == team).values
            fav = np.where(es_l, e[a].values, e[b].values); con = np.where(es_l, e[b].values, e[a].values); okk = ~np.isnan(fav) & ~np.isnan(con)
            mm = (lig.get("lado") or {}).get(key)
            if okk.sum() >= TEND_CFG["min_equipo"] and mm:
                nn = int(okk.sum())
                out["perfil"][key] = {"favor": round((nn * float(np.mean(fav[okk])) / mm + kr) / (nn + kr), 2), "contra": round((nn * float(np.mean(con[okk])) / mm + kr) / (nn + kr), 2),
                                      "fav_media": round(float(np.mean(fav[okk])), 1), "con_media": round(float(np.mean(con[okk])), 1), "n": nn}
    return out

def _tend_p_modelo(m, key, L, op):
    p = m.get("prob") or {}
    if key == "goles":
        po = {1.5: p.get("o15"), 2.5: p.get("o25"), 3.5: p.get("o35")}.get(L)
    elif key == "btts":
        po = p.get("btts")
    else:
        o = (m.get("perfil") or {}).get(_PERFIL_KEY.get(key, ""))
        po = (o or {}).get("lineas", {}).get(str(float(L))) if o else None
    if po is None:
        return None
    return po if op == "over" else 1 - po

def _tend_consejo(mercado, familia, p, por_que, spec, k):
    pm = max(0.05, p - CONSEJO_CFG["buffer"])
    return {"mercado": mercado, "familia": familia, "prob": round(p, 3), "cuota_justa": round(1 / p, 2), "cuota_min": round(1 / pm, 2),
            "nivel": "Alta" if (k >= 4 and p >= 0.66) else "Media", "por_que": por_que, "spec": spec, "tend": True, "senales": int(k)}

def agregar_tendencias(analisis, history):
    inv = {v: k for k, v in FDUK_LEAGUES.items()}; H = history
    codes = [c for c in FDUK_LEAGUES if c in set(H["league_code"])] + [c for c in H["league_code"].unique() if c not in FDUK_LEAGUES]
    tablas, ligas = {}, {}
    for c in codes:
        dh = H[H["league_code"] == c]
        if len(dh) < TEND_CFG["min_liga"] or not any(x in dh.columns for x in ("HC", "HST", "HY")):
            continue
        d = _tend_tabla(dh); seas = sorted(d["season"].unique(), reverse=True)[:TEND_CFG["temporadas"]]; dd = d[d["season"].isin(seas)]
        tablas[c] = d; r = _tend_liga(d)
        r["tasas"] = {}; r["lado"] = {}
        for key, stat, nom, lines in _TEND_SERIES:
            v = _tend_tot(dd, key); ok = ~np.isnan(v)
            if ok.sum() >= TEND_CFG["min_liga"]:
                for L in lines:
                    r["tasas"][(key, L)] = float((v[ok] > L).mean())
                if key in _LADOS:
                    r["lado"][key] = float(np.nanmean(v)) / 2.0
        ligas[c] = r
    fdr = _tend_fdr(ligas)
    pers = _tend_persistencia(tablas)
    sale = []
    for c, r in ligas.items():
        if r["items"]:
            sale.append({"liga": FDUK_LEAGUES.get(c, c), "codigo": c, "n": r["n"], "temporadas": r["temporadas"], "medias": r["medias"],
                         "items": [{k: v for k, v in it.items() if k != "clave"} for it in r["items"][:8]]})
    cache_eq = {}; n_c = n_m = 0
    _lg_eq = {}      # equipo -> su liga doméstica (para Champions/Europa League, que no tienen liga propia)
    for (c, h_, a_) in H[H["league_code"].isin(list(ligas))][["league_code", "home", "away"]].itertuples(index=False):
        _lg_eq[h_] = c; _lg_eq[a_] = c
    for m in analisis.get("matches", []):
        ucl = m["liga"] in ("Champions League", "Europa League")
        cH, cA = ((_lg_eq.get(m["local"]), _lg_eq.get(m["visitante"])) if ucl else (inv.get(m["liga"]),) * 2)
        if cH not in ligas or cA not in ligas:
            continue
        r = ligas[cH]; eq = {}
        for lado, t, cc in (("local", m["local"], cH), ("visitante", m["visitante"], cA)):
            if (cc, t) not in cache_eq:
                d_ = tablas[cc]; sz = sorted(d_["season"].unique(), reverse=True)[:TEND_CFG["temporadas"]]
                cache_eq[(cc, t)] = _tend_equipo(d_[d_["season"].isin(sz)], t, ligas[cc])
            eq[lado] = cache_eq[(cc, t)]
        flag = {} if ucl else {(it["clave"], it["linea"], it["op"]): it for it in r["items"]}
        cand = []
        for key, stat, nom, lines in _TEND_SERIES:
            pn = ((m.get("perfil") or {}).get(_PERFIL_KEY.get(key, "")) or {}).get("nombre") or nom
            for L in lines:
                for op in ("over", "under"):
                    f = lambda po: po if op == "over" else 1 - po
                    a, b = eq["local"]["lineas"].get((key, L)), eq["visitante"]["lineas"].get((key, L))
                    s1 = (key, L, op) in flag
                    s2 = a is not None and f(a["p"]) >= TEND_CFG["lado_min"]; s3 = b is not None and f(b["p"]) >= TEND_CFG["lado_min"]
                    pm = _tend_p_modelo(m, key, L, op); s4 = pm is not None and pm >= TEND_CFG["lado_min"]
                    k = int(s1) + int(s2) + int(s3) + int(s4)
                    if k < 3 or (pm is not None and pm < 0.5) or not (s2 or s3):
                        continue
                    if pm is None:
                        if not (s1 and s2 and s3):
                            continue
                        p = (f(a["p"]) + f(b["p"])) / 2
                    else:
                        p = pm
                    if not (TEND_CFG["p_min"] <= p <= TEND_CFG["p_max"]):
                        continue
                    why = []
                    if pm is not None: why.append(f"Modelo del partido {pm*100:.0f}%")
                    if s1: it = flag[(key, L, op)]; why.append(f"Liga: {it['tasa']*100:.0f}% en {it['n']} partidos, mismo sentido en {len(it['temp'])} temporadas")
                    if s2: why.append(f"{m['local']}: {a['h'] if op == 'over' else a['n'] - a['h']}/{a['n']} en sus últimos partidos")
                    if s3: why.append(f"{m['visitante']}: {b['h'] if op == 'over' else b['n'] - b['h']}/{b['n']} en sus últimos partidos")
                    spec = ({"tipo": "btts", "si": op == "over"} if key == "btts" else {"tipo": "total", "stat": stat, "ambito": "total", "op": op, "linea": L})
                    cand.append((key, op, abs(1 / p - 1.5), _tend_consejo(_tend_etq(key, pn, L, op), "Tendencias", p, why, spec, k)))
        mejores = {}
        for key, op, dist, x in cand:
            if (key, op) not in mejores or dist < mejores[(key, op)][0]:
                mejores[(key, op)] = (dist, x)
        # equipo: remata/saca/recibe mucho y el rival lo permite
        for lado, t, rival, ambito in (("local", m["local"], "visitante", "local"), ("visitante", m["visitante"], "local", "visita")):
            for key in ("sot", "corners", "tarjetas"):
                o = (m.get("perfil") or {}).get(_PERFIL_KEY[key]); pa, pr = eq[lado]["perfil"].get(key), eq[rival]["perfil"].get(key)
                if not o or not pa or not pr:
                    continue
                if pa["favor"] < TEND_CFG["ratio_min"] or pr["contra"] < TEND_CFG["ratio_min"]:
                    continue
                best = None
                for L, pv in (o.get("lineas_local" if lado == "local" else "lineas_visit") or {}).items():
                    if TEND_CFG["p_min"] <= pv <= TEND_CFG["p_max"] and (best is None or abs(1 / pv - 1.5) < abs(1 / best[1] - 1.5)):
                        best = (float(L), pv)
                if best:
                    L, pv = best; k = 3 + int(pa["favor"] >= 1.2 and pr["contra"] >= 1.2)
                    why = [f"Modelo {pv*100:.0f}%", f"{t} {o['nombre'].lower()} a favor ×{pa['favor']:.2f} de la media de su liga (≈{pa['fav_media']}/partido)",
                           f"{rival == 'local' and m['local'] or m['visitante']} permite ×{pr['contra']:.2f} (≈{pr['con_media']}/partido en contra)"]
                    mejores[(key + "_eq", lado)] = (abs(1 / pv - 1.5), _tend_consejo(f"{t}: más de {L:g} {o['nombre'].lower()}", o["nombre"], pv, why,
                                                    {"tipo": "total", "stat": key, "ambito": ambito, "op": "over", "linea": L}, k))
        nuevos = sorted((x for _, x in mejores.values()), key=lambda x: (-x["senales"], -x["prob"]))
        existentes = {x["mercado"]: x for x in m.get("consejos", [])}; add = []
        for x in nuevos:
            if x["mercado"] in existentes:
                e = existentes[x["mercado"]]; e["tend"] = True; e["por_que"] = list(e.get("por_que", [])) + ["Tendencias que coinciden: " + "; ".join(x["por_que"][1:])] if len(x["por_que"]) > 1 else e.get("por_que", [])
            elif len(add) < TEND_CFG["max_por_partido"]:
                add.append(x)
        if add:
            m["consejos"] = m.get("consejos", []) + add; n_c += len(add)
            orden = {"Valor": 0, "Alta": 1, "Media": 2}; m["consejos"].sort(key=lambda x: (orden[x["nivel"]], -x["prob"]))
            niv = [x["nivel"] for x in m["consejos"]]
            m["veredicto"] = ("Hay escenarios consistentes" if ("Alta" in niv or "Valor" in niv) else "Solo escenarios de confianza media")
        def _eqv(e):
            return {"equipo": e["equipo"], "n": e["n"],
                    "items": sorted([{"etq": _tend_etq(k[0], next(s[2] for s in _TEND_SERIES if s[0] == k[0]), k[1], "over" if v["p"] >= 0.5 else "under"),
                                      "p": round(max(v["p"], 1 - v["p"]), 3), "h": v["h"] if v["p"] >= 0.5 else v["n"] - v["h"], "n": v["n"]}
                                     for k, v in e["lineas"].items() if max(v["p"], 1 - v["p"]) >= 0.62], key=lambda x: -x["p"])[:5],
                    "perfil": {k: v for k, v in e["perfil"].items()}}
        m["tend"] = {"liga": ([] if ucl else [{k: v for k, v in it.items() if k != "clave"} for it in r["items"][:6]]), "local": _eqv(eq["local"]), "visitante": _eqv(eq["visitante"])}
        n_m += 1
    dest = []
    for mm in analisis.get("matches", []):
        for x in mm.get("consejos", [])[:2]:
            if x["nivel"] in ("Alta", "Valor"):
                dest.append({**x, "partido": mm["partido"], "fecha": mm["fecha"], "hora": mm["hora"], "liga": mm["liga"], "local": mm["local"], "visitante": mm["visitante"]})
    dest.sort(key=lambda x: ({"Valor": 0, "Alta": 1}[x["nivel"]], -x["prob"])); analisis["consejos"] = dest[:40]
    analisis["tendencias"] = {"ligas": sale, "persistencia": pers, "fdr": fdr, "ventana": TEND_CFG["ventana"],
                              "nota": "Las casas conocen las tendencias de su liga y ajustan la línea: una tendencia no es ventaja por sí sola. Se usa como señal junto al modelo, y el seguimiento mide si se cumple."}
    print(f" 🔎 Tendencias: {sum(len(s['items']) for s in sale)} de liga en {len(sale)} ligas · {n_c} consejos nuevos en {n_m} partidos" +
          (f" · persistencia: {pers['mantienen_pct']}% de {pers['n']} se mantuvieron en la última temporada" if pers else ""))
    return analisis

print("✅ Tendencias de liga y equipo listas")
