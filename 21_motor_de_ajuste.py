# ══════════════════════════════════════════════════════════════════════════
# CELDA 22 — MOTOR DE AJUSTE (Poisson ponderado con contracción, L-BFGS)
# ══════════════════════════════════════════════════════════════════════════
def _ridge_poisson_fit(h, a, yh, ya, w, n, reg):
    """
    Minimiza  Σ w·[λ - y·log λ]  +  reg·(‖ataque‖² + ‖defensa‖²)
      λ_local     = exp(mu + hfa + ataque[local]  - defensa[visita])
      λ_visitante = exp(mu       + ataque[visita] - defensa[local])
    con gradiente analítico. 'y' puede ser no entero (goles suavizados).
    """
    def f(th):
        mu, hfa = th[0], th[1]
        att, dfn = th[2:2 + n], th[2 + n:]
        eh = mu + hfa + att[h] - dfn[a]
        ea = mu + att[a] - dfn[h]
        lh, la = np.exp(eh), np.exp(ea)
        nll = (w * (lh - yh * eh)).sum() + (w * (la - ya * ea)).sum() + reg * (att @ att + dfn @ dfn)
        rh, ra = w * (lh - yh), w * (la - ya)
        g = np.empty_like(th)
        g[0] = rh.sum() + ra.sum()
        g[1] = rh.sum()
        g[2:2 + n] = np.bincount(h, rh, n) + np.bincount(a, ra, n) + 2 * reg * att
        g[2 + n:] = -np.bincount(a, rh, n) - np.bincount(h, ra, n) + 2 * reg * dfn
        return nll, g
    th0 = np.zeros(2 + 2 * n)
    th0[0] = np.log(max(0.3, float((w * (yh + ya)).sum() / (2 * w.sum()))))
    r = minimize(f, th0, jac=True, method="L-BFGS-B", options={"maxiter": 1000, "ftol": 1e-10, "gtol": 1e-7, "maxls": 40})
    if (not np.isfinite(r.fun)) or (not np.all(np.isfinite(r.x))) or ((not r.success) and float(np.max(np.abs(r.jac))) > 1e-3):
        raise RuntimeError(f"Ajuste Poisson no convergió: success={r.success}, status={r.status}, message={r.message}")
    mu, hfa = float(r.x[0]), float(r.x[1])
    att, dfn = r.x[2:2 + n], r.x[2 + n:]
    return mu, hfa, att, dfn

def _fit_rho(lh, la, gh, ga, w):
    """Ajusta rho sujeto a tau>0 para todos los marcadores bajos observados."""
    m00 = (gh == 0) & (ga == 0); m01 = (gh == 0) & (ga == 1)
    m10 = (gh == 1) & (ga == 0); m11 = (gh == 1) & (ga == 1)
    eps = 1e-7
    lower = -0.25
    upper = 0.10
    if m01.any(): lower = max(lower, float(np.max(-1.0 / np.maximum(lh[m01], eps))))
    if m10.any(): lower = max(lower, float(np.max(-1.0 / np.maximum(la[m10], eps))))
    if m00.any(): upper = min(upper, float(np.min(1.0 / np.maximum(lh[m00] * la[m00], eps))))
    if m11.any(): upper = min(upper, 1.0 - eps)
    lower += eps; upper -= eps
    if not np.isfinite(lower + upper) or lower >= upper:
        return 0.0
    def nll(rho):
        t = np.ones_like(lh, dtype=float)
        t[m00] = 1 - lh[m00] * la[m00] * rho
        t[m01] = 1 + lh[m01] * rho
        t[m10] = 1 + la[m10] * rho
        t[m11] = 1 - rho
        if np.any(t <= 0) or not np.all(np.isfinite(t)):
            return np.inf
        return float(-(w * np.log(t)).sum())
    result = minimize_scalar(nll, bounds=(lower, upper), method="bounded", options={"xatol": 1e-8})
    return float(result.x) if result.success and np.isfinite(result.fun) else 0.0

def _laplace_cov(h, a, lh, la, yh, ya, w, n, reg):
    """Aproximación de Laplace: covarianza de los parámetros = (Hessiano)^-1 × dispersión.
    Hessiano del objetivo de _ridge_poisson_fit; parámetros ordenados [mu, hfa, ataque(n), defensa(n)]."""
    p = 2 + 2 * n; N = len(h); ar = np.arange(N)
    Xh = np.zeros((N, p)); Xa = np.zeros((N, p))
    Xh[:, 0] = 1; Xh[:, 1] = 1; Xh[ar, 2 + h] = 1; Xh[ar, 2 + n + a] = -1
    Xa[:, 0] = 1; Xa[ar, 2 + a] = 1; Xa[ar, 2 + n + h] = -1
    H = (Xh * (w * lh)[:, None]).T @ Xh + (Xa * (w * la)[:, None]).T @ Xa
    H[np.arange(2, p), np.arange(2, p)] += 2 * reg
    H += 1e-9 * np.eye(p)
    phi = float(np.clip(((w * (yh - lh) ** 2 / lh).sum() + (w * (ya - la) ** 2 / la).sum()) / (2 * w.sum()), 0.2, 2.0))
    return np.linalg.inv(H) * phi

def team_loglam_sd(m: dict, homes, aways):
    """Desviación estándar de log λ_local, log λ_visitante y su covarianza (Laplace).
    Equipos sin datos suman la varianza a priori de la contracción (1/(2·reg) por parámetro)."""
    idx = m["teams"]; n = len(idx); S = m["cov"]; p = 2 + 2 * n
    hi = idx.get_indexer(homes); ai = idx.get_indexer(aways); N = len(hi); ar = np.arange(N)
    Ch = np.zeros((N, p)); Ca = np.zeros((N, p))
    Ch[:, 0] = 1; Ch[:, 1] = 1; Ca[:, 0] = 1
    okh, oka = hi >= 0, ai >= 0
    Ch[ar[okh], 2 + hi[okh]] += 1; Ca[ar[okh], 2 + n + hi[okh]] -= 1
    Ch[ar[oka], 2 + n + ai[oka]] -= 1; Ca[ar[oka], 2 + ai[oka]] += 1
    vh = np.einsum("ij,jk,ik->i", Ch, S, Ch); va = np.einsum("ij,jk,ik->i", Ca, S, Ca)
    cv = np.einsum("ij,jk,ik->i", Ch, S, Ca)
    prior = 1.0 / (2.0 * V4["reg"])
    vh = vh + prior * ((~okh).astype(float) + (~oka)); va = va + prior * ((~okh).astype(float) + (~oka))
    return np.sqrt(np.clip(vh, 1e-12, None)), np.sqrt(np.clip(va, 1e-12, None)), cv

# ── Incertidumbre de estimación por probabilidad (método delta sobre la covarianza de Laplace) ──
INCERT_CFG = {"q": 0.80, "ancho_max": 0.10, "conf_min": 40.0, "z_obs": 1.0, "z_desc": 1.5}
_UNC_KEYS = ["L", "X", "V", "O15", "O25", "O35", "BTTS", "1X", "X2", "12", "DNB_L", "DNB_V"]
_UNC_OUT = {"L": "local", "X": "empate", "V": "visitante", "O15": "o15", "O25": "o25", "O35": "o35", "BTTS": "btts",
            "1X": "x1", "X2": "x2", "12": "d12", "DNB_L": "dnb_l", "DNB_V": "dnb_v"}

def prob_sd_v4(lh, la, rho, sd_h, sd_a, cov_ha, eps=0.05):
    """SD de cada probabilidad del MODELO por el método delta: mueve log λ ±eps y propaga la covarianza.
    Mide la incertidumbre por poca muestra, no el azar del partido."""
    lh = np.asarray(lh, float); la = np.asarray(la, float)
    P = lambda a, b: market_probs(score_matrices(lh * np.exp(a), la * np.exp(b), rho))
    ph, mh, pa, ma = P(eps, 0), P(-eps, 0), P(0, eps), P(0, -eps)
    out = {}
    for k in _UNC_KEYS:
        gh = (ph[k] - mh[k]) / (2 * eps); ga = (pa[k] - ma[k]) / (2 * eps)
        out[k] = np.sqrt(np.clip(gh ** 2 * sd_h ** 2 + ga ** 2 * sd_a ** 2 + 2 * gh * ga * cov_ha, 0, None))
    out["U25"] = out["O25"]
    return out

def _z80():
    from scipy.stats import norm
    return float(norm.ppf(0.5 + INCERT_CFG["q"] / 2))

def decidir_v4(conf, sd, p_modelo, fair_p):
    """APOSTAR / OBSERVAR / DESCARTAR según muestra, ancho del intervalo y desacuerdo del modelo con el mercado."""
    C = INCERT_CFG; motivos = []; grave = False
    mitad = _z80() * sd
    if conf < C["conf_min"]:
        motivos.append(f"muestra pobre (confianza {conf:.0f}%)")
    if mitad > C["ancho_max"]:
        motivos.append(f"intervalo ancho (±{mitad * 100:.0f} pts)")
    z = None if (fair_p is None or sd <= 0) else (p_modelo - fair_p) / sd
    if z is not None and z <= -C["z_desc"]:
        motivos.append(f"el modelo ve claramente menos probabilidad que el mercado (z={z:.1f})"); grave = True
    elif z is not None and z <= -C["z_obs"]:
        motivos.append(f"el modelo ve menos probabilidad que el mercado (z={z:.1f})")
    if grave:
        return "DESCARTAR", motivos
    return ("OBSERVAR" if motivos else "APOSTAR"), motivos

def fit_count_model(dl: pd.DataFrame, ref_date, ycols=("goals_h", "goals_a"), xi=None, reg=None,
                    window_days=None, min_matches=None, shot_w=0.0, with_rho=False, with_disp=False, boot=None, with_cov=False):
    """
    Ajusta el modelo con los partidos de `dl` ANTERIORES a ref_date (sin fuga temporal).
    Sirve para goles (with_rho, shot_w) y para corners/tarjetas (with_disp). Si shot_w>0, la respuesta se suaviza con tiros a puerta y el ajuste es una pseudo/quasi-verosimilitud, no un MLE Poisson puro.
    Devuelve un dict con ratings por equipo, o None si no hay muestra suficiente.
    """
    xi = V4["xi"] if xi is None else xi
    reg = V4["reg"] if reg is None else reg
    window_days = V4["window_days"] if window_days is None else window_days
    min_matches = V4["min_matches"] if min_matches is None else min_matches
    d = dl[(dl["date"] < ref_date) & (dl["date"] >= ref_date - pd.Timedelta(days=window_days))]
    d = d.dropna(subset=list(ycols))
    if len(d) < min_matches:
        return None
    teams = pd.Index(pd.concat([d["home"], d["away"]]).unique())
    h = teams.get_indexer(d["home"]); a = teams.get_indexer(d["away"])
    days = (ref_date - d["date"]).dt.total_seconds().to_numpy() / 86400.0
    w = np.exp(-xi * days)
    if boot is not None:                      # bootstrap bayesiano: pesos aleatorios exponenciales
        w = w * boot.exponential(1.0, len(w))
    yh = d[ycols[0]].to_numpy(float); ya = d[ycols[1]].to_numpy(float)
    gh, ga = yh.copy(), ya.copy()
    if shot_w > 0 and "HST" in d.columns:
        sh, sa = d["HST"].to_numpy(float), d["AST"].to_numpy(float)
        ok = ~(np.isnan(sh) | np.isnan(sa))
        if ok.sum() >= 50 and (w[ok] * (sh[ok] + sa[ok])).sum() > 0:
            conv = (w[ok] * (yh[ok] + ya[ok])).sum() / (w[ok] * (sh[ok] + sa[ok])).sum()
            yh = np.where(ok, (1 - shot_w) * yh + shot_w * sh * conv, yh)
            ya = np.where(ok, (1 - shot_w) * ya + shot_w * sa * conv, ya)
    n = len(teams)
    mu, hfa, att, dfn = _ridge_poisson_fit(h, a, yh, ya, w, n, reg * 1.0)
    m = {"teams": teams, "att": att, "dfn": dfn, "mu": mu, "hfa": hfa, "rho": 0.0, "k": 200.0,
         "neff": pd.Series(
              (np.bincount(h, w, n) + np.bincount(a, w, n)) ** 2 /
              np.maximum(np.bincount(h, w ** 2, n) + np.bincount(a, w ** 2, n), 1e-12), index=teams),
         "fb_att": float(np.sort(att)[:3].mean()), "fb_dfn": float(np.sort(dfn)[:3].mean()),
         "n_matches": int(len(d))}
    lh = np.exp(mu + hfa + att[h] - dfn[a]); la = np.exp(mu + att[a] - dfn[h])
    if with_rho:
        m["rho"] = _fit_rho(lh, la, gh, ga, w)
    if with_cov:
        m["cov"] = _laplace_cov(h, a, lh, la, yh, ya, w, n, reg * 1.0)
    if with_disp:
        den = (w * ((yh - lh) ** 2 - lh)).sum() + (w * ((ya - la) ** 2 - la)).sum()
        num = (w * lh ** 2).sum() + (w * la ** 2).sum()
        m["k"] = float(np.clip(num / den, 2.0, 200.0)) if den > 0 else 200.0
    return m

def predict_lambdas_v4(m: dict, homes, aways):
    """λ local y visitante. Equipos sin datos usan el promedio de los 3 más débiles
    de la liga (típico de recién ascendidos) y se marcan con neff=0."""
    idx = m["teams"]
    hi = idx.get_indexer(homes); ai = idx.get_indexer(aways)
    att_h = np.where(hi >= 0, m["att"][hi], m["fb_att"]); dfn_h = np.where(hi >= 0, m["dfn"][hi], m["fb_dfn"])
    att_a = np.where(ai >= 0, m["att"][ai], m["fb_att"]); dfn_a = np.where(ai >= 0, m["dfn"][ai], m["fb_dfn"])
    lh = np.exp(m["mu"] + m["hfa"] + att_h - dfn_a)
    la = np.exp(m["mu"] + att_a - dfn_h)
    neff_h = np.where(hi >= 0, m["neff"].to_numpy()[np.clip(hi, 0, None)], 0.0)
    neff_a = np.where(ai >= 0, m["neff"].to_numpy()[np.clip(ai, 0, None)], 0.0)
    return lh, la, neff_h, neff_a

print("✅ Motor de ajuste V4 listo")
