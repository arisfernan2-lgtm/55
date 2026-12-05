# ══════════════════════════════════════════════════════════════════════════
# CELDA 65 — PARÁMETROS VALIDADOS (en vez de números puestos a mano)
# ══════════════════════════════════════════════════════════════════════════
# Con tu histórico (ligas con estadísticas) y SOLO información anterior a cada partido, se prueba qué valores predicen mejor:
#  · Duelo de fortalezas: cuánto encoger los cocientes hacia ×1.00 (k) con ventanas de 5 y 10 partidos → error cuadrático vs "solo la media de la liga".
#    También mide si el duelo acierta el sentido (más/menos que la media) según su umbral, para fijar el umbral y decirte cuánta señal hay.
#  · Tendencias de equipo: cuánto encoger la tasa reciente hacia la de la liga (k) y qué ventana (5/10/15/20) → log loss vs "solo la tasa de la liga".
# Resultado en caché 14 días (parametros_opt.json, junto a tus boletos). Si un equipo no aporta información, el k óptimo sale muy grande (= casi ignorarlo).
OPT_CFG = {"cache_dias": 14, "temporadas": 3, "min_partidos": 300, "k_ratio": [2, 4, 6, 8, 12, 20, 40], "k_tasa": [4, 8, 10, 15, 25, 50, 100], "ventanas_tasa": [5, 10, 15, 20],
           "umbrales": [0.05, 0.08, 0.10, 0.15, 0.20], "prec_min": 0.55, "n_min_umbral": 300}

def _opt_ruta():
    return os.path.join(os.path.dirname(BOLETOS_CFG["ruta"]), "parametros_opt.json")

def _opt_roll(team, vals, N, minp):
    s = pd.Series(vals, dtype=float); prev = s.groupby(team).shift(1); g = prev.groupby(team)
    m = g.rolling(N, min_periods=minp).mean().reset_index(level=0, drop=True).reindex(s.index).values
    c = g.rolling(N, min_periods=1).count().reset_index(level=0, drop=True).reindex(s.index).values
    return m, c

def _opt_largo(d, key):
    n = len(d); h, a = d[key + "_h"].values.astype(float), d[key + "_a"].values.astype(float)
    team = np.concatenate([d["home"].values, d["away"].values]); idx = np.concatenate([np.arange(n), np.arange(n)])
    o = np.argsort(idx, kind="mergesort")
    return team[o], np.concatenate([h, a])[o], np.concatenate([a, h])[o], idx[o], np.concatenate([np.zeros(n, int), np.ones(n, int)])[o]

def _opt_duelo_liga(d, N, burn=60):
    """Por estadística: arrays (esperado vs real) para cada k, y total esperado/real para el análisis de sentido."""
    out = {}
    minN = DUELO_CFG["min_n"][N] if N in DUELO_CFG["min_n"] else max(3, N // 2)
    for key, nom, *_ in _DUELO_STATS:
        if (~np.isnan(d[key + "_h"].values)).sum() < OPT_CFG["min_partidos"]:
            continue
        team, fav, con, idx, lado = _opt_largo(d, key)
        mf, cn = _opt_roll(team, fav, N, minN); mc, _c = _opt_roll(team, con, N, minN)
        n = len(d); H, A = d[key + "_h"].values.astype(float), d[key + "_a"].values.astype(float)
        get = lambda arr, l: arr[lado == l]          # filas de local (0) y visitante (1), ordenadas por partido
        mf_h, mf_a, mc_h, mc_a, c_h, c_a = get(mf, 0), get(mf, 1), get(mc, 0), get(mc, 1), get(cn, 0), get(cn, 1)
        lgh = pd.Series(H).expanding(burn).mean().shift(1).values; lga = pd.Series(A).expanding(burn).mean().shift(1).values; side = (lgh + lga) / 2
        ok = ~(np.isnan(mf_h) | np.isnan(mf_a) | np.isnan(mc_h) | np.isnan(mc_a) | np.isnan(lgh) | np.isnan(H) | np.isnan(A))
        if ok.sum() < 150:
            continue
        res = {"ok": ok, "H": H, "A": A, "lgh": lgh, "lga": lga}
        for k in OPT_CFG["k_ratio"]:
            rf = lambda m, c: (c * m / side + k) / (c + k)
            res[k] = (lgh * rf(mf_h, c_h) * rf(mc_a, c_a), lga * rf(mf_a, c_a) * rf(mc_h, c_h))
        out[key] = res
    return out

def _opt_tasas_liga(d, w, k_list, burn=60):
    """Log loss de predecir 'over' de una línea con la tasa reciente de ambos equipos (encogida) frente a la tasa de la liga."""
    n = len(d); sal = {}
    series = {"goles": (lambda t: t["gh"], 2.5), "corners": (None, 9.5), "tarjetas": (None, 4.5), "sot": (None, 8.5)}
    tot = {"goles": d["goles_h"].values + d["goles_a"].values, "corners": d["corners_h"].values + d["corners_a"].values,
           "tarjetas": d["tarjetas_h"].values + d["tarjetas_a"].values, "sot": d["sot_h"].values + d["sot_a"].values}
    for key, (_f, L) in series.items():
        v = tot[key]
        if (~np.isnan(v)).sum() < OPT_CFG["min_partidos"]:
            continue
        y = np.where(np.isnan(v), np.nan, (v > L).astype(float)); pl = pd.Series(y).expanding(burn).mean().shift(1).values
        team = np.concatenate([d["home"].values, d["away"].values]); idx = np.concatenate([np.arange(n), np.arange(n)]); o = np.argsort(idx, kind="mergesort")
        yy = np.concatenate([y, y])[o]; lado = np.concatenate([np.zeros(n, int), np.ones(n, int)])[o]
        m, c = _opt_roll(team[o], yy, w, max(3, w // 2)); mh, ma, ch, ca = m[lado == 0], m[lado == 1], c[lado == 0], c[lado == 1]
        ok = ~(np.isnan(mh) | np.isnan(ma) | np.isnan(y) | np.isnan(pl)); 
        if ok.sum() < 150:
            continue
        ll = lambda p: -(y[ok] * np.log(np.clip(p[ok], 1e-4, 1 - 1e-4)) + (1 - y[ok]) * np.log(np.clip(1 - p[ok], 1e-4, 1 - 1e-4)))
        base = ll(pl); res = {"base": base.sum(), "n": int(ok.sum())}
        for k in k_list:
            ph = (mh * ch + k * pl) / (ch + k); pa = (ma * ca + k * pl) / (ca + k); res[k] = ll((ph + pa) / 2).sum()
        sal[key] = res
    return sal

def optimizar_parametros(hist, refrescar=False):
    ruta = _opt_ruta()
    if not refrescar and os.path.exists(ruta):
        try:
            c = json.load(open(ruta, encoding="utf-8"))
            if (datetime.now() - datetime.fromisoformat(c["generado"])).days < OPT_CFG["cache_dias"]:
                _opt_aplicar(c); print(" 🧪 Parámetros validados (caché)"); return c
        except Exception:
            pass
    resumen = {"generado": datetime.now().isoformat()}
    ligas = []
    for code, dh in hist.groupby("league_code"):
        if len(dh) < OPT_CFG["min_partidos"] or "HST" not in dh.columns or dh["HST"].notna().sum() < OPT_CFG["min_partidos"]:
            continue
        d = _duelo_tabla(dh); seas = sorted(d["season"].unique(), reverse=True)[:OPT_CFG["temporadas"]]; d = d[d["season"].isin(seas)].reset_index(drop=True)
        ligas.append((code, d))
    if not ligas:
        r = {**resumen, "motivo": "sin ligas con estadísticas suficientes"}; return r
    # ── Duelo: k por ventana y sentido del total
    dres = {}
    for N in DUELO_CFG["ventanas"]:
        score = {k: [] for k in OPT_CFG["k_ratio"]}; por_stat = {}; sentido = []; RR = [(code, _opt_duelo_liga(d, N)) for code, d in ligas]
        for code, R in RR:
            for key, r in R.items():
                ok = r["ok"]; e0 = ((r["H"] - r["lgh"])[ok] ** 2).sum() + ((r["A"] - r["lga"])[ok] ** 2).sum()
                for k in OPT_CFG["k_ratio"]:
                    eh, ea = r[k]; e1 = ((r["H"] - eh)[ok] ** 2).sum() + ((r["A"] - ea)[ok] ** 2).sum()
                    score[k].append(e1 / e0); por_stat.setdefault(key, {}).setdefault(k, []).append(e1 / e0)
        mk = {k: float(np.mean(v)) for k, v in score.items() if v}
        if not mk:
            continue
        kbest = min(mk, key=mk.get)
        for code, R in RR:                                               # sentido con el k elegido
            for key, r in R.items():
                ok = r["ok"]; eh, ea = r[kbest]; lt = (r["lgh"] + r["lga"])[ok]; sentido.append(np.column_stack([(eh + ea)[ok] / lt - 1, (r["H"] + r["A"])[ok] / lt - 1]))
        S = np.vstack(sentido) if sentido else np.zeros((0, 2)); tabla = []
        for u in OPT_CFG["umbrales"]:
            m = np.abs(S[:, 0]) >= u
            if m.sum():
                hit = float((np.sign(S[m, 0]) == np.sign(S[m, 1])).mean()); tabla.append({"umbral": u, "n": int(m.sum()), "precision": round(hit, 3)})
        dres[str(N)] = {"k": kbest, "mejora_mse_pct": round((1 - mk[kbest]) * 100, 1), "curva": {str(k): round(v, 4) for k, v in mk.items()}, "sentido": tabla,
                        "por_estadistica": {s: round((1 - float(np.mean(v[kbest]))) * 100, 1) for s, v in por_stat.items() if kbest in v}}
    # ── Tendencias de equipo: k y ventana
    tbest = None; tcur = {}
    for w in OPT_CFG["ventanas_tasa"]:
        tot = {k: 0.0 for k in OPT_CFG["k_tasa"]}; base = 0.0; n = 0
        for code, d in ligas:
            for key, r in _opt_tasas_liga(d, w, OPT_CFG["k_tasa"]).items():
                base += r["base"]; n += r["n"]
                for k in OPT_CFG["k_tasa"]:
                    tot[k] += r[k]
        if n:
            kb = min(tot, key=tot.get); tcur[w] = {"k": kb, "mejora_logloss_pct": round((1 - tot[kb] / base) * 100, 2), "n": n}
            if tbest is None or tot[kb] / base < tbest[2]:
                tbest = (w, kb, tot[kb] / base, n)
    r = {**resumen, "duelo": dres, "tasas": {"ventanas": tcur, "mejor": ({"ventana": tbest[0], "k": tbest[1], "mejora_pct": round((1 - tbest[2]) * 100, 2), "n": tbest[3]} if tbest else None)}}
    try:
        os.makedirs(os.path.dirname(ruta), exist_ok=True); json.dump(r, open(ruta, "w", encoding="utf-8"), ensure_ascii=False)
    except Exception as e:
        print(f"  ⚠ no pude guardar parametros_opt.json: {e}")
    _opt_aplicar(r)
    for N, x in dres.items():
        print(f"   Duelo {N} partidos: k óptimo {x['k']} · reduce el error {x['mejora_mse_pct']}% frente a usar solo la media de la liga · sentido: " + " | ".join(f"≥{int(t['umbral']*100)}% → {int(t['precision']*100)}% (n={t['n']})" for t in x["sentido"]))
    if tbest:
        print(f"   Tendencias de equipo: mejor ventana {tbest[0]} partidos con k={tbest[1]} · mejora el log loss {round((1 - tbest[2]) * 100, 2)}% sobre usar solo la tasa de la liga")
    return r

def _opt_aplicar(r):
    for N, x in (r.get("duelo") or {}).items():
        DUELO_CFG["k"][int(N)] = float(x["k"])
        ok = [t for t in x.get("sentido", []) if t["precision"] >= OPT_CFG["prec_min"] and t["n"] >= OPT_CFG["n_min_umbral"]]
        if ok and int(N) == max(DUELO_CFG["ventanas"]):
            DUELO_CFG["umbral_tot"] = min(t["umbral"] for t in ok)
    m = (r.get("tasas") or {}).get("mejor")
    if m:
        TEND_CFG["ventana"] = int(m["ventana"]); TEND_CFG["k_equipo"] = float(m["k"])

print("✅ Parámetros validados listos")
