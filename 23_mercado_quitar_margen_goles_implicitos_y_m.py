# ══════════════════════════════════════════════════════════════════════════
# CELDA 24 — MERCADO: quitar margen, goles implícitos y mezcla
# ══════════════════════════════════════════════════════════════════════════
def devig_odds(O, method=None):
    """Probabilidades justas a partir de cuotas decimales (N×k). 'power' resuelve
    Σ (1/cuota)^c = 1 y corrige mejor el sesgo favorito-longshot que normalizar."""
    method = method or V4["devig"]
    O = np.asarray(O, float)
    valid = np.isfinite(O).all(axis=1) & (O > 1.0).all(axis=1)
    imp = np.full_like(O, np.nan, dtype=float)
    imp[valid] = 1.0 / O[valid]
    ok = valid
    out = np.full_like(imp, np.nan)
    if not ok.any():
        return out
    x = imp[ok]
    if method == "prop":
        out[ok] = x / x.sum(axis=1, keepdims=True)
        return out
    lo = np.ones(len(x)); hi = np.full(len(x), 8.0)
    bracket_ok = (x.sum(axis=1) >= 1.0) & ((x ** hi[:, None]).sum(axis=1) <= 1.0)
    if not bracket_ok.all():
        # Si el mercado no tiene margen positivo o el bracket no contiene la raíz,
        # no publicamos una probabilidad justa engañosa.
        valid_rows = np.zeros(len(x), dtype=bool)
        valid_rows[bracket_ok] = True
        tmp = np.full_like(x, np.nan)
        if valid_rows.any():
            xx = x[valid_rows]; l = lo[valid_rows]; h = hi[valid_rows]
            for _ in range(60):
                mid = (l + h) / 2
                big = (xx ** mid[:, None]).sum(axis=1) > 1
                l = np.where(big, mid, l); h = np.where(big, h, mid)
            tmp[valid_rows] = xx ** ((l + h) / 2)[:, None]
        out[np.where(ok)[0]] = tmp
        return out
    for _ in range(60):
        mid = (lo + hi) / 2
        big = (x ** mid[:, None]).sum(axis=1) > 1
        lo = np.where(big, mid, lo); hi = np.where(big, hi, mid)
    out[ok] = x ** ((lo + hi) / 2)[:, None]
    return out

def implied_lambdas_v4(p1, p2, pov, rho, lh0, la0, iters=15):
    """
    Busca (λ local, λ visitante) cuyo modelo Dixon-Coles reproduce las probabilidades
    justas del mercado (gana local, gana visitante, Over 2.5). Gauss-Newton vectorizado.
    Con eso el mercado aporta información a TODOS los mercados derivados (BTTS, O1.5, O3.5...).
    """
    p1, p2, pov = (np.asarray(v, float) for v in (p1, p2, pov))
    N = len(p1)
    has = ~(np.isnan(p1) | np.isnan(p2))
    has_ou = has & ~np.isnan(pov)
    tgt = np.stack([np.where(has, p1, 0), np.where(has, p2, 0), np.where(has_ou, pov, 0)], 1)
    wg = np.stack([has.astype(float), has.astype(float), has_ou.astype(float)], 1)
    x = np.log(np.stack([lh0, la0], 1))
    def f(xx):
        P = market_probs(score_matrices(np.exp(xx[:, 0]), np.exp(xx[:, 1]), rho))
        return np.stack([P["L"], P["V"], P["O25"]], 1)
    eps = 1e-4
    for _ in range(iters):
        r = (f(x) - tgt) * wg
        J = np.empty((N, 3, 2))
        for j in range(2):
            xp = x.copy(); xp[:, j] += eps
            J[:, :, j] = ((f(xp) - tgt) * wg - r) / eps
        A = np.einsum("nij,nik->njk", J, J) + 1e-6 * np.eye(2)
        b = -np.einsum("nij,ni->nj", J, r)
        step = np.linalg.solve(A, b[..., None])[..., 0]
        x = x + np.clip(step, -0.4, 0.4)
    return np.exp(x[:, 0]), np.exp(x[:, 1]), has

def pool_lambdas(lm_h, lm_a, lk_h, lk_a, has, a=None):
    """Mezcla geométrica modelo/mercado: exp(a·log λ_modelo + (1-a)·log λ_mercado)."""
    a = V4["pool_a"] if a is None else a
    ph = np.where(has, np.exp(a * np.log(lm_h) + (1 - a) * np.log(lk_h)), lm_h)
    pa = np.where(has, np.exp(a * np.log(lm_a) + (1 - a) * np.log(lk_a)), lm_a)
    return ph, pa

def blend_market_probs(P, P_model, f3, f2, a=None):
    """
    Para 1X2 y Over/Under 2.5 (los mercados que SÍ tienen cuota) mezcla log-lineal exacta entre
    la probabilidad del modelo y la justa del mercado: p ∝ p_modelo^a · p_mercado^(1-a).
    Con a=0 devuelve el mercado tal cual (sin el pequeño error de ajuste de la matriz).
    Los demás mercados (BTTS, Over 1.5/3.5, doble oportunidad...) quedan como los da la matriz.
    """
    a = V4["pool_a"] if a is None else a
    P = {k: np.array(v, float) for k, v in P.items()}
    def pool(keys, fair):
        ok = ~np.isnan(fair).any(axis=1)
        if not ok.any():
            return
        pm = np.clip(np.stack([P_model[k] for k in keys], 1), 1e-9, 1)
        pk = np.clip(np.where(ok[:, None], fair, pm), 1e-9, 1)
        x = pm ** a * pk ** (1 - a)
        x /= x.sum(axis=1, keepdims=True)
        for i, k in enumerate(keys):
            P[k] = np.where(ok, x[:, i], P[k])
    pool(["L", "X", "V"], f3)
    pool(["O25", "U25"], f2)
    P["1X"] = P["L"] + P["X"]; P["X2"] = P["X"] + P["V"]; P["12"] = P["L"] + P["V"]
    P["DNB_L"] = P["L"] / np.clip(P["L"] + P["V"], 1e-9, None); P["DNB_V"] = P["V"] / np.clip(P["L"] + P["V"], 1e-9, None)
    return P

def odds_matrix(df, cols):
    return np.stack([pd.to_numeric(df[c], errors="coerce").to_numpy(float) if c in df.columns
                     else np.full(len(df), np.nan) for c in cols], 1)

def market_inputs(df, prefix="Avg"):
    """Probabilidades justas 1X2 y Over/Under 2.5 desde columnas Avg* del DataFrame."""
    o3 = odds_matrix(df, [f"{prefix}H", f"{prefix}D", f"{prefix}A"])
    o2 = odds_matrix(df, [f"{prefix}>2.5", f"{prefix}<2.5"])
    f3, f2 = devig_odds(o3), devig_odds(o2)
    return f3[:, 0], f3[:, 1], f3[:, 2], f2[:, 0]

print("✅ Mezcla con el mercado lista")
