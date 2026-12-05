# ══════════════════════════════════════════════════════════════════════════
# CELDA 26 — WALK-FORWARD: predicciones fuera de muestra y comparación
# ══════════════════════════════════════════════════════════════════════════
def wf_predict_v4(hist: pd.DataFrame, start, end, xi=None, reg=None, shot_w=None,
                  refit_days=None, window_days=None):
    """
    Para cada bloque de `refit_days` entre start y end, ajusta el modelo SOLO con partidos
    anteriores al bloque y predice los partidos del bloque. Devuelve λ, rho y confianza.
    """
    xi = V4["xi"] if xi is None else xi; reg = V4["reg"] if reg is None else reg
    shot_w = V4["shot_w"] if shot_w is None else shot_w
    refit_days = refit_days or V4["refit_days"]; window_days = window_days or V4["window_days"]
    parts = []
    for lg, dl in hist.groupby("league_code"):
        dl = dl.sort_values("date")
        t0 = start
        while t0 < end:
            t1 = t0 + pd.Timedelta(days=refit_days)
            blk = dl[(dl["date"] >= t0) & (dl["date"] < t1)]
            if len(blk):
                m = fit_count_model(dl, t0, xi=xi, reg=reg, window_days=window_days, shot_w=shot_w, with_rho=True)
                if m is not None:
                    lh, la, nh, na = predict_lambdas_v4(m, blk["home"], blk["away"])
                    parts.append(pd.DataFrame({"lm_h": lh, "lm_a": la, "rho": m["rho"],
                                               "neff": np.minimum(nh, na)}, index=blk.index))
            t0 = t1
    return pd.concat(parts) if parts else pd.DataFrame()

def _outcome_arrays(df):
    gh, ga = df["goals_h"].to_numpy(), df["goals_a"].to_numpy()
    return {"res": np.where(gh > ga, 0, np.where(gh == ga, 1, 2)), "tg": gh + ga,
            "btts": ((gh > 0) & (ga > 0)).astype(int)}

def eval_probs_v4(P, df):
    """Métricas fuera de muestra: log loss 1X2, RPS, y log loss/Brier de los mercados de goles."""
    y = _outcome_arrays(df); n = len(df); eps = 1e-9
    p3 = np.stack([P["L"], P["X"], P["V"]], 1)
    ll = -np.mean(np.log(np.clip(p3[np.arange(n), y["res"]], eps, 1)))
    o = np.zeros((n, 3)); o[np.arange(n), y["res"]] = 1
    rps = float(np.mean(0.5 * ((np.cumsum(p3, 1) - np.cumsum(o, 1))[:, :2] ** 2).sum(1)))
    out = {"n": n, "logloss_1x2": round(float(ll), 4), "rps": round(rps, 4)}
    for name, key, yy in (("O25", "O25", (y["tg"] > 2.5)), ("O15", "O15", (y["tg"] > 1.5)),
                          ("O35", "O35", (y["tg"] > 3.5)), ("BTTS", "BTTS", y["btts"] == 1)):
        p = np.clip(P[key], eps, 1 - eps); yy = yy.astype(float)
        out[f"logloss_{name}"] = round(float(-np.mean(yy * np.log(p) + (1 - yy) * np.log(1 - p))), 4)
        out[f"brier_{name}"] = round(float(np.mean((p - yy) ** 2)), 4)
    return out

def build_probs_v4(pred: pd.DataFrame, df: pd.DataFrame, a=None, use_market=True):
    """De λ del modelo (y, si hay cuotas, del mercado) a todas las probabilidades."""
    a = V4["pool_a"] if a is None else a
    lm_h, lm_a, rho = pred["lm_h"].to_numpy(), pred["lm_a"].to_numpy(), pred["rho"].to_numpy()
    Pm = market_probs(score_matrices(lm_h, lm_a, rho))
    if not use_market:
        return Pm, (lm_h, lm_a)
    f3 = devig_odds(odds_matrix(df, ["AvgH", "AvgD", "AvgA"])); f2 = devig_odds(odds_matrix(df, ["Avg>2.5", "Avg<2.5"]))
    lk_h, lk_a, has = implied_lambdas_v4(f3[:, 0], f3[:, 2], f2[:, 0], rho, lm_h, lm_a)
    lh, la = pool_lambdas(lm_h, lm_a, lk_h, lk_a, has, a)
    P = blend_market_probs(market_probs(score_matrices(lh, la, rho)), Pm, f3, f2, a)
    return P, (lh, la)

def fit_pool_weight(pred: pd.DataFrame, df: pd.DataFrame, grid=None):
    """Elige el peso del modelo (a) que minimiza log loss 1X2 + O2.5 fuera de muestra."""
    grid = grid if grid is not None else [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 1.0]
    res = {}
    for a in grid:
        P, _ = build_probs_v4(pred, df, a=a)
        m = eval_probs_v4(P, df)
        res[a] = m["logloss_1x2"] + m["logloss_O25"]
    best = min(res, key=res.get)
    return best, res

def wf_predict_counts_v4(hist: pd.DataFrame, start, end, ycols=("HC", "AC"), refit_days=None, step=1):
    """Walk-forward para corners (HC, AC) o tarjetas (CH, CA): μ local, μ visitante y dispersión k."""
    refit_days = refit_days or V4["refit_days"]
    h = hist
    if "CH" in ycols and "CH" not in h.columns:
        h = h.assign(CH=h["HY"] + h["HR"], CA=h["AY"] + h["AR"])
    parts = []
    for lg, dl in h.groupby("league_code"):
        dl = dl.sort_values("date")
        t0 = start
        while t0 < end:
            t1 = t0 + pd.Timedelta(days=refit_days)
            blk = dl[(dl["date"] >= t0) & (dl["date"] < t1)].iloc[::step]
            if len(blk):
                m = fit_count_model(dl, t0, ycols, with_disp=True, min_matches=100)
                if m is not None:
                    mh, ma, nh, na = predict_lambdas_v4(m, blk["home"], blk["away"])
                    base = dl[(dl["date"] < t0) & (dl["date"] >= t0 - pd.Timedelta(days=V4["window_days"]))]
                    parts.append(pd.DataFrame({"mu_h": mh, "mu_a": ma, "k": m["k"], "neff": np.minimum(nh, na),
                                               "base_tot_mean": float((base[ycols[0]] + base[ycols[1]]).mean())}, index=blk.index))
            t0 = t1
    return pd.concat(parts) if parts else pd.DataFrame()


def baseline_v3_predictions(hist: pd.DataFrame, start, end, sims=40_000, warmup_from=None):
    """Probabilidades del modelo V2/V3 ACTUAL (λ por promedios+ELO, Monte Carlo) para los mismos
    partidos, con el mismo criterio sin fuga temporal. Sirve de línea base para comparar."""
    rows = {}
    for lg, dl in hist.groupby("league_code"):
        dl = dl.sort_values("date").reset_index()
        if warmup_from is not None:
            dl = dl[dl["date"] >= warmup_from].reset_index(drop=True)
        gen, hr, ar = {}, {}, {}
        for i in range(len(dl)):
            r = dl.iloc[i]
            if start <= r["date"] < end and i >= 80:
                es = {r["home"]: {"home": hr.get(r["home"], 1500.0), "general": gen.get(r["home"], 1500.0)},
                      r["away"]: {"away": ar.get(r["away"], 1500.0), "general": gen.get(r["away"], 1500.0)}}
                train = dl.iloc[:i]
                lh, la = compute_lambdas_v2(train, r["home"], r["away"], es)
                pr = simulate(lh, la, sims=sims, seed=7)
                rows[r["index"]] = {"L": pr["L%"], "X": pr["X%"], "V": pr["V%"], "O15": pr["O15"],
                                    "O25": pr["O25"], "O35": pr["O35"], "BTTS": pr["BTTS"]}
            g = elo_update({r["home"]: gen.get(r["home"], 1500.0), r["away"]: gen.get(r["away"], 1500.0)},
                           r["home"], r["away"], r["goals_h"], r["goals_a"])
            gen[r["home"]], gen[r["away"]] = g[r["home"]], g[r["away"]]
            t1 = elo_update({r["home"]: hr.get(r["home"], 1500.0), r["away"]: 1500.0}, r["home"], r["away"], r["goals_h"], r["goals_a"])
            hr[r["home"]] = t1[r["home"]]
            t2 = elo_update({r["home"]: 1500.0, r["away"]: ar.get(r["away"], 1500.0)}, r["home"], r["away"], r["goals_h"], r["goals_a"])
            ar[r["away"]] = t2[r["away"]]
    return pd.DataFrame.from_dict(rows, orient="index")

print("✅ Walk-forward V4 listo")
