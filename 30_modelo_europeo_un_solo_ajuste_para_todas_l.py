# ══════════════════════════════════════════════════════════════════════════
# CELDA 41 — MODELO EUROPEO: UN SOLO AJUSTE PARA TODAS LAS LIGAS, CONECTADAS POR LA CHAMPIONS
# ══════════════════════════════════════════════════════════════════════════
def _fit_group(h, a, yh, ya, w, n, reg, gi, G, reg_g, uf):
    """Como _ridge_poisson_fit, pero con efecto de liga (ataque y defensa por grupo, contracción débil) y nivel de goles propio de
    la Champions. Los grupos solo se comparan entre sí por los partidos europeos."""
    def f(th):
        mu, hfa, mu_u = th[0], th[1], th[2]
        att, dfn = th[3:3 + n], th[3 + n:3 + 2 * n]
        ga, gd = th[3 + 2 * n:3 + 2 * n + G], th[3 + 2 * n + G:]
        A = att + ga[gi]; D = dfn + gd[gi]
        eh = mu + hfa + mu_u * uf + A[h] - D[a]; ea = mu + mu_u * uf + A[a] - D[h]
        lh, la = np.exp(eh), np.exp(ea)
        nll = (w * (lh - yh * eh)).sum() + (w * (la - ya * ea)).sum() + reg * (att @ att + dfn @ dfn) + reg_g * (ga @ ga + gd @ gd)
        rh, ra = w * (lh - yh), w * (la - ya)
        gA = np.bincount(h, rh, n) + np.bincount(a, ra, n); gD = -np.bincount(a, rh, n) - np.bincount(h, ra, n)
        g = np.empty_like(th)
        g[0] = rh.sum() + ra.sum(); g[1] = rh.sum(); g[2] = (uf * (rh + ra)).sum()
        g[3:3 + n] = gA + 2 * reg * att; g[3 + n:3 + 2 * n] = gD + 2 * reg * dfn
        g[3 + 2 * n:3 + 2 * n + G] = np.bincount(gi, gA, G) + 2 * reg_g * ga
        g[3 + 2 * n + G:] = np.bincount(gi, gD, G) + 2 * reg_g * gd
        return nll, g
    th0 = np.zeros(3 + 2 * n + 2 * G)
    th0[0] = np.log(max(0.3, float((w * (yh + ya)).sum() / (2 * w.sum()))))
    r = minimize(f, th0, jac=True, method="L-BFGS-B", options={"maxiter": 1000, "ftol": 1e-10, "gtol": 1e-7, "maxls": 40})
    if (not np.isfinite(r.fun)) or (not np.all(np.isfinite(r.x))) or ((not r.success) and float(np.max(np.abs(r.jac))) > 1e-3):
        raise RuntimeError(f"Ajuste europeo no convergió: success={r.success}, status={r.status}, message={r.message}")
    t = r.x
    return t[0], t[1], t[2], t[3:3 + n], t[3 + n:3 + 2 * n], t[3 + 2 * n:3 + 2 * n + G], t[3 + 2 * n + G:]

def construir_base_europea(history: pd.DataFrame, ucl: pd.DataFrame) -> pd.DataFrame:
    """Une las ligas domésticas y la Champions (solo partidos jugados) en una tabla; marca la liga de cada partido."""
    cols = ["date", "home", "away", "goals_h", "goals_a", "league_code", "HST", "AST"]
    d1 = history.reindex(columns=cols).copy()
    d2 = ucl.dropna(subset=["goals_h", "goals_a"]).copy()
    d2["league_code"] = "UCL"; d2["HST"] = np.nan; d2["AST"] = np.nan
    d2 = d2.reindex(columns=cols)
    out = pd.concat([d1, d2], ignore_index=True)
    out["goals_h"] = out["goals_h"].astype(float); out["goals_a"] = out["goals_a"].astype(float)
    return out.sort_values("date").reset_index(drop=True)

def fit_europeo(base: pd.DataFrame, ref_date, xi=None, reg=4.0, reg_g=2.0, window_days=None, shot_w=None, min_matches=300, use_groups=True):
    xi = V4["xi"] if xi is None else xi
    window_days = V4["window_days"] if window_days is None else window_days; shot_w = V4["shot_w"] if shot_w is None else shot_w
    d = base[(base["date"] < ref_date) & (base["date"] >= ref_date - pd.Timedelta(days=window_days))].dropna(subset=["goals_h", "goals_a"])
    if len(d) < min_matches:
        return None
    teams = pd.Index(pd.concat([d["home"], d["away"]]).unique())
    h = teams.get_indexer(d["home"]); a = teams.get_indexer(d["away"])
    # grupo = liga doméstica en la que más juega el equipo; sin partidos domésticos → 'OTROS'
    dom = d[d["league_code"] != "UCL"]
    lg = pd.concat([dom[["home", "league_code"]].rename(columns={"home": "t"}), dom[["away", "league_code"]].rename(columns={"away": "t"})])
    mapa_g = lg.groupby("t")["league_code"].agg(lambda s: s.value_counts().index[0]).to_dict() if len(lg) else {}
    glab = sorted(set(mapa_g.values())) + ["OTROS"]
    gi = np.array([glab.index(mapa_g.get(t, "OTROS")) if use_groups else 0 for t in teams]); G = len(glab)
    w = np.exp(-xi * (ref_date - d["date"]).dt.total_seconds().to_numpy() / 86400.0)
    uf = (d["league_code"] == "UCL").to_numpy(float)
    yh = d["goals_h"].to_numpy(float); ya = d["goals_a"].to_numpy(float); gh, ga_ = yh.copy(), ya.copy()
    if shot_w > 0:
        sh, sa = d["HST"].to_numpy(float), d["AST"].to_numpy(float); ok = ~(np.isnan(sh) | np.isnan(sa))
        if ok.sum() >= 50:
            conv = (w[ok] * (yh[ok] + ya[ok])).sum() / (w[ok] * (sh[ok] + sa[ok])).sum()
            yh = np.where(ok, (1 - shot_w) * yh + shot_w * sh * conv, yh); ya = np.where(ok, (1 - shot_w) * ya + shot_w * sa * conv, ya)
    n = len(teams)
    mu, hfa, mu_u, att, dfn, ga, gd = _fit_group(h, a, yh, ya, w, n, reg, gi, G, reg_g if use_groups else 1e6, uf)
    A = att + ga[gi]; D = dfn + gd[gi]
    lh = np.exp(mu + hfa + mu_u * uf + A[h] - D[a]); la = np.exp(mu + mu_u * uf + A[a] - D[h])
    rho = _fit_rho(lh, la, gh, ga_, w)
    return {"teams": teams, "att": A, "dfn": D, "mu": mu, "hfa": hfa, "mu_u": mu_u, "rho": rho, "grupo": dict(zip(teams, np.array(glab)[gi])),
            "neff": pd.Series(
              (np.bincount(h, w, n) + np.bincount(a, w, n)) ** 2 /
              np.maximum(np.bincount(h, w ** 2, n) + np.bincount(a, w ** 2, n), 1e-12), index=teams), "fb_att": float(np.sort(A)[:3].mean()),
            "fb_dfn": float(np.sort(D)[:3].mean()), "n_matches": int(len(d))}

def predecir_europeo(m, homes, aways):
    idx = m["teams"]; hi = idx.get_indexer(homes); ai = idx.get_indexer(aways)
    A_h = np.where(hi >= 0, m["att"][hi], m["fb_att"]); D_h = np.where(hi >= 0, m["dfn"][hi], m["fb_dfn"])
    A_a = np.where(ai >= 0, m["att"][ai], m["fb_att"]); D_a = np.where(ai >= 0, m["dfn"][ai], m["fb_dfn"])
    lh = np.exp(m["mu"] + m["hfa"] + m["mu_u"] + A_h - D_a); la = np.exp(m["mu"] + m["mu_u"] + A_a - D_h)
    nv = m["neff"].to_numpy()
    nh = np.where(hi >= 0, nv[np.clip(hi, 0, None)], 0.0); na = np.where(ai >= 0, nv[np.clip(ai, 0, None)], 0.0)
    return lh, la, nh, na

print("✅ Modelo europeo listo")
