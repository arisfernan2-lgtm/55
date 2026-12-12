# ══════════════════════════════════════════════════════════════════════════
# CELDA 58 — MOTOR 55: CONTEXTO (descanso, carga, puntería, forma) + ÚLTIMOS 5 PARTIDOS CON ESTADÍSTICAS
# ══════════════════════════════════════════════════════════════════════════
# Idea: el modelo base (Dixon-Coles) predice goles esperados λ. Aquí se ajusta una 2.ª etapa tipo "stacking":
#   goles ~ Poisson( λ_modelo_fuera_de_muestra · exp(β·contexto) )   con regresión ridge.
# Contexto (todo calculado SOLO con partidos anteriores): descanso (días desde el último partido, incluida Champions/Europa League),
# carga (partidos en 14 días), puntería (goles − conversión·tiros a puerta: la "suerte" regresa a la media) y forma (goles − λ esperado).
# El ajuste SOLO se activa si mejora la verosimilitud en una muestra posterior no vista (z ≥ 1.64). Si no, el panel lo dice y no toca nada.
M55 = {"dias": 700, "cache_dias": 7, "ridge": 25.0, "z_min": 1.64, "clip": 0.15, "test_frac": 0.35, "forma_n": 5, "suerte_n": 8,
       "carga_dias": 14, "refit_dias": 28, "n_min": 800}
M55_F = ["descanso_propio", "descanso_rival", "carga_propia", "carga_rival", "punteria_propia", "punteria_rival", "forma_propia", "forma_rival"]
M55_TXT = {"descanso_propio": "Descanso propio", "descanso_rival": "Descanso del rival", "carga_propia": "Carga propia (14 d)", "carga_rival": "Carga del rival",
           "punteria_propia": "Puntería propia (suerte)", "punteria_rival": "Suerte del rival al defender", "forma_propia": "Forma ofensiva propia",
           "forma_rival": "Forma defensiva del rival"}
M55_LIGA = {"UCL": "Champions", "UEL": "Europa League", "SEL": "Selección"}

def _m55_ruta():
    return os.path.join(os.path.dirname(BOLETOS_CFG["ruta"]), "motor55.json")

def _m55_utc(s):
    return pd.to_datetime(s, utc=True)

def _m55_europa(hist):
    """Partidos europeos (jugados y por jugar) con nombres alineados al histórico; vacío si no hay."""
    try:
        e = alinear_nombres_ucl(fetch_ucl_raw(), hist)
        e = e.copy(); e["date"] = _m55_utc(e["date"]); return e
    except Exception as ex:
        print(f"  ⚠ Motor 55: sin partidos europeos ({type(ex).__name__})"); return pd.DataFrame(columns=["date", "home", "away", "goals_h", "goals_a", "comp"])

def _m55_largo(df, lm=None):
    """Tabla por equipo-partido: [team, opp, date, gf, gc, sf, sa, lf, la, is_home, idx]."""
    n = len(df); gh, ga = df["goals_h"].to_numpy(float), df["goals_a"].to_numpy(float)
    sh = df["HST"].to_numpy(float) if "HST" in df else np.full(n, np.nan); sa_ = df["AST"].to_numpy(float) if "AST" in df else np.full(n, np.nan)
    lmh = lm["lm_h"].reindex(df.index).to_numpy(float) if lm is not None else np.full(n, np.nan)
    lma = lm["lm_a"].reindex(df.index).to_numpy(float) if lm is not None else np.full(n, np.nan)
    d = df["date"].to_numpy(); ix = np.arange(n)
    H = pd.DataFrame({"team": df["home"].to_numpy(), "opp": df["away"].to_numpy(), "date": d, "gf": gh, "gc": ga, "sf": sh, "sa": sa_, "lf": lmh, "la": lma, "is_home": 1, "idx": ix})
    A = pd.DataFrame({"team": df["away"].to_numpy(), "opp": df["home"].to_numpy(), "date": d, "gf": ga, "gc": gh, "sf": sa_, "sa": sh, "lf": lma, "la": lmh, "is_home": 0, "idx": ix})
    return pd.concat([H, A], ignore_index=True).sort_values(["team", "date", "idx"], kind="mergesort").reset_index(drop=True)

def _m55_estado(L, conv):
    """Estado de cada equipo ANTES de cada uno de sus partidos (sin fuga): descanso, carga, puntería ofensiva/defensiva, forma."""
    g = L.groupby("team", sort=False)
    prev = g["date"].shift(1)
    L["descanso"] = np.log(np.clip((L["date"] - prev).dt.total_seconds() / 86400.0, 2, 14).fillna(7.0) / 5.0)
    carga = np.zeros(len(L)); pos = 0
    for _, idx in g.indices.items():
        t = L["date"].to_numpy()[idx].astype("datetime64[s]").astype(np.int64) / 86400.0
        j = np.searchsorted(t, t, "left"); i = np.searchsorted(t, t - M55["carga_dias"], "left"); carga[idx] = (j - i) / 3.0 - 1.0
    L["carga"] = carga
    def roll(col, k):
        s = g[col].transform(lambda x: x.shift(1).rolling(k, min_periods=1).mean()); c = g[col].transform(lambda x: x.shift(1).rolling(k, min_periods=1).count())
        return (s * c / (c + 3.0)).fillna(0.0)          # contracción: con pocos datos pesa poco
    L["_pa"] = L["gf"] - conv * L["sf"]; L["_pd"] = L["gc"] - conv * L["sa"]; L["_fa"] = L["gf"] - L["lf"]; L["_fd"] = L["gc"] - L["la"]
    L["punt_a"] = roll("_pa", M55["suerte_n"]); L["punt_d"] = roll("_pd", M55["suerte_n"])
    L["forma_a"] = roll("_fa", M55["forma_n"]); L["forma_d"] = roll("_fd", M55["forma_n"])
    return L

def _m55_matriz(L, idx_obj):
    """Para cada partido de idx_obj arma X de local y visitante (8 variables cada una)."""
    pos = {(int(i), int(h)): k for k, (i, h) in enumerate(zip(L["idx"], L["is_home"]))}
    A = L[["descanso", "carga", "punt_a", "punt_d", "forma_a", "forma_d"]].to_numpy(float)
    def fila(i, own_home):
        o = A[pos[(int(i), own_home)]]; r = A[pos[(int(i), 1 - own_home)]]
        return [o[0], r[0], o[1], r[1], o[2], r[3], o[4], r[5]]
    Xh = np.array([fila(i, 1) for i in idx_obj], float); Xa = np.array([fila(i, 0) for i in idx_obj], float)
    return Xh, Xa

def _m55_fit(X, y, off, ridge):
    mu, sd = X.mean(0), X.std(0) + 1e-9; Z = (X - mu) / sd
    def f(b):
        e = off + Z @ b; lam = np.exp(np.clip(e, -8, 8))
        return (lam - y * e).sum() + 0.5 * ridge * (b @ b), Z.T @ (lam - y) + ridge * b
    r = minimize(f, np.zeros(Z.shape[1]), jac=True, method="L-BFGS-B")
    lam = np.exp(np.clip(off + Z @ r.x, -8, 8)); Hs = (Z * lam[:, None]).T @ Z + ridge * np.eye(Z.shape[1])
    se = np.sqrt(np.diag(np.linalg.inv(Hs)))
    return r.x, mu, sd, se

def _m55_ll(y, e):
    return y * e - np.exp(e) - gammaln(y + 1)

def entrenar_motor55(hist, refrescar=False):
    ruta = _m55_ruta()
    if not refrescar and os.path.exists(ruta):
        try:
            c = json.load(open(ruta, encoding="utf-8"))
            if (datetime.now() - datetime.fromisoformat(c["generado"])).days < M55["cache_dias"]:
                return c
        except Exception:
            pass
    h = hist.copy().reset_index(drop=True); h["date"] = _m55_utc(h["date"]); h = h.sort_values("date").reset_index(drop=True)
    tmax = h["date"].max(); ts = tmax - pd.Timedelta(days=M55["dias"])
    lm = wf_predict_v4(h, ts, tmax + pd.Timedelta(days=1), refit_days=M55["refit_dias"])
    if lm is None or len(lm) < M55["n_min"]:
        return {"activo": False, "generado": datetime.now().isoformat(), "motivo": f"muestra fuera de muestra insuficiente ({0 if lm is None else len(lm)} partidos)"}
    eu = _m55_europa(h)
    cols = ["date", "home", "away", "goals_h", "goals_a"]
    base = pd.concat([h[cols + [c for c in ("HST", "AST") if c in h.columns]], eu[cols]], ignore_index=True).sort_values("date", kind="mergesort")
    base["_src"] = np.where(base.index.isin(h.index) & (base["date"].isin(h["date"])), 0, 1)
    # índice estable: las filas del histórico conservan su índice original para casar con lm
    base = pd.concat([h[cols + [c for c in ("HST", "AST") if c in h.columns]].assign(_src=0), eu[cols].assign(_src=1).set_axis(range(10**7, 10**7 + len(eu)))]).sort_values("date", kind="mergesort")
    ok = (h["HST"].notna() & h["AST"].notna()) if "HST" in h else pd.Series(False, index=h.index)
    conv = float((h.loc[ok, "goals_h"] + h.loc[ok, "goals_a"]).sum() / max(1.0, (h.loc[ok, "HST"] + h.loc[ok, "AST"]).sum())) if ok.any() else 0.3
    L = _m55_estado(_m55_largo(base, lm), conv)
    objetivo = [i for i in lm.index if i in set(base.index)]
    pos = {ix: k for k, ix in enumerate(base.index)}; objpos = np.array([pos[i] for i in objetivo])
    Xh, Xa = _m55_matriz(L, objpos)
    yh, ya = h.loc[objetivo, "goals_h"].to_numpy(float), h.loc[objetivo, "goals_a"].to_numpy(float)
    oh, oa = np.log(lm.loc[objetivo, "lm_h"].to_numpy(float)), np.log(lm.loc[objetivo, "lm_a"].to_numpy(float))
    fechas = h.loc[objetivo, "date"].to_numpy(); orden = np.argsort(fechas); n = len(orden); cut = int(n * (1 - M55["test_frac"]))
    tr, te = orden[:cut], orden[cut:]
    def apilar(ix):
        return np.vstack([Xh[ix], Xa[ix]]), np.concatenate([yh[ix], ya[ix]]), np.concatenate([oh[ix], oa[ix]])
    X, y, o = apilar(tr); b, mu, sd, _ = _m55_fit(X, y, o, M55["ridge"])
    d = (_m55_ll(yh[te], oh[te] + ((Xh[te] - mu) / sd) @ b) + _m55_ll(ya[te], oa[te] + ((Xa[te] - mu) / sd) @ b)) - (_m55_ll(yh[te], oh[te]) + _m55_ll(ya[te], oa[te]))
    z = float(d.mean() / (d.std(ddof=1) / np.sqrt(len(d)) + 1e-12)); ganancia = float(d.mean())
    activo = bool(ganancia > 0 and z >= M55["z_min"])
    Xf, yf, of = apilar(orden); bf, muf, sdf, sef = _m55_fit(Xf, yf, of, M55["ridge"])
    res = {"activo": activo, "generado": datetime.now().isoformat(), "n": int(n), "n_test": int(len(te)), "ganancia_ll_por_partido": round(ganancia, 5), "z": round(z, 2),
           "conv_gol_por_tiro_puerta": round(conv, 3), "b": bf.tolist(), "mu": muf.tolist(), "sd": sdf.tolist(), "z_coef": (bf / sef).round(2).tolist(),
           "coefs": {M55_F[i]: {"b": round(float(bf[i]), 4), "z": round(float(bf[i] / sef[i]), 2)} for i in range(len(bf))},
           "motivo": "activo: mejora fuera de muestra" if activo else "inactivo: no mejora de forma significativa fuera de muestra"}
    try:
        os.makedirs(os.path.dirname(ruta), exist_ok=True); json.dump(res, open(ruta, "w", encoding="utf-8"), ensure_ascii=False)
    except Exception as ex:
        print(f"  ⚠ no pude guardar el caché del Motor 55: {ex}")
    return res

def _m55_factores(analisis, hist, mot):
    """Factores multiplicativos (local, visitante) por partido, con el estado de cada equipo al día del partido."""
    h = hist.copy().reset_index(drop=True); h["date"] = _m55_utc(h["date"]); cols = ["date", "home", "away", "goals_h", "goals_a"]
    eu = _m55_europa(h); ms = analisis.get("matches", [])
    fx = pd.DataFrame([{"date": _m55_utc(pd.Timestamp(m["fecha"])), "home": m["local"], "away": m["visitante"], "goals_h": np.nan, "goals_a": np.nan} for m in ms])
    ex = [c for c in ("HST", "AST") if c in h.columns]
    base = pd.concat([h[cols + ex].assign(_src=0), eu[eu["goals_h"].notna()][cols].assign(_src=1), fx.assign(_src=2)], ignore_index=True).sort_values("date", kind="mergesort")
    L = _m55_estado(_m55_largo(base, None), mot.get("conv_gol_por_tiro_puerta", 0.3))
    fxpos = np.array([k for k, ix in enumerate(base.index) if base.loc[ix, "_src"] == 2]) if False else np.where(base["_src"].to_numpy() == 2)[0]
    Xh, Xa = _m55_matriz(L, fxpos); b, mu, sd = np.array(mot["b"]), np.array(mot["mu"]), np.array(mot["sd"])
    # el orden de fxpos sigue el orden de base (fecha); lo devolvemos ligado al partido por (fecha, local, visitante)
    claves = [(base.iloc[k]["date"], base.iloc[k]["home"], base.iloc[k]["away"]) for k in fxpos]
    eh = np.clip(((Xh - mu) / sd) @ b, -M55["clip"], M55["clip"]); ea = np.clip(((Xa - mu) / sd) @ b, -M55["clip"], M55["clip"])
    return {c: (float(np.exp(x)), float(np.exp(y))) for c, x, y in zip(claves, eh, ea)}, {c: (Xh[i], Xa[i]) for i, c in enumerate(claves)}

def agregar_motor55(analisis, hist, refrescar=False):
    mot = entrenar_motor55(hist, refrescar)
    analisis["motor55"] = {k: v for k, v in mot.items() if k not in ("b", "mu", "sd", "z_coef")}
    if not mot.get("activo"):
        print(f" 🧮 Motor 55: {mot.get('motivo')} (z={mot.get('z')})"); return analisis
    fac, _ = _m55_factores(analisis, hist, mot); rho0 = float((analisis.get("modelo_eu") or {}).get("rho", -0.08)); n = 0
    for m in analisis.get("matches", []):
        if str(m.get("liga", "")).startswith("Selecciones"):
            continue
        f = fac.get((_m55_utc(pd.Timestamp(m["fecha"])), m["local"], m["visitante"]))
        if f is None or (abs(f[0] - 1) < 5e-4 and abs(f[1] - 1) < 5e-4):
            continue
        fh, fa = f; rho = float(m.get("rho", rho0)); mercado = bool(m.get("mercado_usado"))
        m["ajuste55"] = {"local": round(fh, 3), "visitante": round(fa, 3), "lm_antes": [m.get("lm_local"), m.get("lm_visit")], "lambda_antes": [m["lambda_local"], m["lambda_visit"]]}
        if m.get("lm_local") is not None:
            m["lm_local"], m["lm_visit"] = round(m["lm_local"] * fh, 4), round(m["lm_visit"] * fa, 4)
            P = market_probs(score_matrices([m["lm_local"]], [m["lm_visit"]], [rho]))
        else:
            P = None
        if not mercado:      # sin cuotas (Champions…): el λ del partido ES el del modelo → se ajusta también; con mercado, el precio ya recoge el contexto
            m["lambda_local"], m["lambda_visit"] = round(m["lambda_local"] * fh, 4), round(m["lambda_visit"] * fa, 4)
            Q = market_probs(score_matrices([m["lambda_local"]], [m["lambda_visit"]], [rho]))
            pk = {"local": "L", "empate": "X", "visitante": "V", "o15": "O15", "o25": "O25", "o35": "O35", "btts": "BTTS", "u25": "U25", "x1": "1X", "x2": "X2", "d12": "12", "dnb_l": "DNB_L", "dnb_v": "DNB_V"}
            for k, v in pk.items():
                if k in m.get("prob", {}): m["prob"][k] = round(float(Q[v][0]), 4)
            ts = top_scores(score_matrices([m["lambda_local"]], [m["lambda_visit"]], [rho])[0], 1)[0]; m["marcador_top"] = f"{ts[0]} ({round(ts[1] * 100, 1)}%)"
            P = Q if P is None else P
        if P is not None and "prob_modelo_puro" in m:
            for k, v in {"local": "L", "empate": "X", "visitante": "V", "o25": "O25", "btts": "BTTS"}.items():
                if k in m["prob_modelo_puro"]: m["prob_modelo_puro"][k] = round(float(P[v][0]), 4)
        n += 1
    print(f" 🧮 Motor 55 ACTIVO (z={mot['z']}, +{mot['ganancia_ll_por_partido']:.4f} log-verosimilitud/partido fuera de muestra): {n} partidos ajustados")
    return analisis

# ── ÚLTIMOS 5 PARTIDOS CON ESTADÍSTICAS ──────────────────────────────────────────────────────────────────────────────────
def _m55_base_stats(hist):
    h = hist.copy(); h["date"] = _m55_utc(h["date"])
    cols = ["date", "home", "away", "goals_h", "goals_a", "league_code", "HC", "AC", "HST", "AST", "HY", "AY", "HR", "AR", "HS", "AS", "HF", "AF"]
    h = h.reindex(columns=cols)
    eu = _m55_europa(h); e = eu[eu["goals_h"].notna()].copy(); e["league_code"] = e["comp"] if "comp" in e else "UCL"; e = e.reindex(columns=cols)
    partes = [h, e]
    sel = globals().get("SEL_DF")
    if sel is not None and len(sel):
        s = sel.copy(); s["date"] = _m55_utc(s["date"]); s["league_code"] = "SEL"; partes.append(s.reindex(columns=cols))
    return pd.concat(partes, ignore_index=True).sort_values("date", kind="mergesort").reset_index(drop=True)

def _m55_ult(base, equipo, fecha, n=5):
    d = base[((base["home"] == equipo) | (base["away"] == equipo)) & (base["date"] < fecha) & base["goals_h"].notna()].tail(n)
    filas = []
    f = lambda v: None if pd.isna(v) else int(round(float(v)))
    for r in d.itertuples():
        loc = r.home == equipo; gf, gc = (r.goals_h, r.goals_a) if loc else (r.goals_a, r.goals_h)
        par = lambda a, b: (f(a if loc else b), f(b if loc else a))
        cf, cc = par(r.HC, r.AC); sf, sc = par(r.HST, r.AST); tf, tc = par(r.HY + r.HR if not (pd.isna(r.HY) or pd.isna(r.HR)) else np.nan, r.AY + r.AR if not (pd.isna(r.AY) or pd.isna(r.AR)) else np.nan)
        rf, rc = par(r.HS, r.AS); ff, fc = par(r.HF, r.AF)
        filas.append({"fecha": r.date.strftime("%Y-%m-%d"), "sede": "L" if loc else "V", "rival": r.away if loc else r.home, "gf": int(gf), "gc": int(gc),
                      "res": "G" if gf > gc else ("E" if gf == gc else "P"), "comp": M55_LIGA.get(r.league_code, FDUK_LEAGUES.get(r.league_code, str(r.league_code))),
                      "corn": [cf, cc], "sot": [sf, sc], "tarj": [tf, tc], "tiros": [rf, rc], "faltas": [ff, fc]})
    def prom(k, i):
        v = [x[k][i] for x in filas if x[k][0] is not None and x[k][1] is not None]
        return round(float(np.mean(v)), 1) if len(v) >= 2 else None
    p = {"n": len(filas), "gf": round(float(np.mean([x["gf"] for x in filas])), 1) if filas else None, "gc": round(float(np.mean([x["gc"] for x in filas])), 1) if filas else None,
         "n_stats": sum(1 for x in filas if x["corn"][0] is not None), "corn": [prom("corn", 0), prom("corn", 1)], "sot": [prom("sot", 0), prom("sot", 1)], "tarj": [prom("tarj", 0), prom("tarj", 1)], "tiros": [prom("tiros", 0), prom("tiros", 1)], "faltas": [prom("faltas", 0), prom("faltas", 1)]}
    return {"filas": filas[::-1], "prom": p}      # más reciente primero

def agregar_ultimos5(analisis, hist, n=5):
    base = _m55_base_stats(hist); k = 0
    for m in analisis.get("matches", []):
        try:
            fch = _m55_utc(pd.Timestamp(m["fecha"]))
            m["ult5"] = {"local": _m55_ult(base, m["local"], fch, n), "visitante": _m55_ult(base, m["visitante"], fch, n)}; k += 1
        except Exception:
            continue
    print(f" 📋 Últimos {n} partidos con estadísticas: {k} partidos")
    return analisis

RANK_CFG = {"n": 10, "dias": 75, "min_partidos": 5}

def ranking_equipos(hist, n=None):
    """Por liga y equipo: promedio (a favor / en contra) de remates, tiros a puerta, corners, tarjetas y faltas en sus últimos `n` partidos (local y visitante)."""
    n = n or RANK_CFG["n"]; h = hist.copy(); h["date"] = _m55_utc(h["date"]); out = {}
    corte = h["date"].max() - pd.Timedelta(days=RANK_CFG["dias"])
    for code, g in h.groupby("league_code"):
        g = g.sort_values("date"); filas = []
        for e in sorted(set(g["home"]) | set(g["away"])):
            d = g[((g["home"] == e) | (g["away"] == e))].tail(n)
            if len(d) < RANK_CFG["min_partidos"] or d["date"].max() < corte:
                continue
            loc = (d["home"] == e).to_numpy()
            def par(a, b):
                f = np.where(loc, d[a], d[b]).astype(float); c = np.where(loc, d[b], d[a]).astype(float); return f, c
            def av(x):
                x = x[~np.isnan(x)]
                return round(float(x.mean()), 1) if len(x) >= 3 else None
            tf = par("HS", "AS"); sf = par("HST", "AST"); cf = par("HC", "AC"); ff = par("HF", "AF")
            yh = (d["HY"].fillna(np.nan) + d["HR"].fillna(0)).to_numpy(float); ya = (d["AY"] + d["AR"].fillna(0)).to_numpy(float)
            yf, yc = np.where(loc, yh, ya), np.where(loc, ya, yh)
            fila = {"e": e, "n": int(len(d)), "tiros": [av(tf[0]), av(tf[1])], "sot": [av(sf[0]), av(sf[1])], "corn": [av(cf[0]), av(cf[1])], "tarj": [av(yf), av(yc)], "faltas": [av(ff[0]), av(ff[1])]}
            if fila["tiros"][0] is not None:
                filas.append(fila)
        if filas:
            out[M55_LIGA.get(code, FDUK_LEAGUES.get(code, str(code)))] = filas
    return out

def agregar_ranking_equipos(analisis, hist):
    analisis["ranking_equipos"] = ranking_equipos(hist)
    print(f" 📊 Ranking de equipos: {sum(len(v) for v in analisis['ranking_equipos'].values())} equipos en {len(analisis['ranking_equipos'])} ligas")
    return analisis

print("✅ Motor 55 listo")
