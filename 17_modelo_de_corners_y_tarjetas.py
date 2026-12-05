# ══════════════════════════════════════════════════════════════════════════
# CELDA 17 — MODELO DE CORNERS Y TARJETAS (datos reales, Binomial Negativa)
# ══════════════════════════════════════════════════════════════════════════
def _weighted_rate(d: pd.DataFrame, team: str, col_h: str, col_a: str,
                   as_of: Optional[pd.Timestamp] = None) -> Tuple[float, float, int]:
    """Promedio ponderado por recencia de (a favor, en contra) para un equipo."""
    h = d[(d["home"] == team) & d[col_h].notna() & d[col_a].notna()].tail(N_FORM)
    a = d[(d["away"] == team) & d[col_h].notna() & d[col_a].notna()].tail(N_FORM)
    rows = pd.concat([h.assign(_home=True), a.assign(_home=False)]).sort_values("date").tail(N_FORM)
    if rows.empty:
        return np.nan, np.nan, 0
    ref = as_of if as_of is not None else pd.Timestamp.now(tz="UTC")
    days = (ref - rows["date"]).dt.days.clip(lower=1).to_numpy()
    w = np.exp(-DECAY_ALPHA * days)
    fav = np.where(rows["_home"], rows[col_h], rows[col_a])
    con = np.where(rows["_home"], rows[col_a], rows[col_h])
    return float(np.dot(fav, w) / w.sum()), float(np.dot(con, w) / w.sum()), int(len(rows))

def _nb_sample(rng, mean: float, disp: float, size: int) -> np.ndarray:
    """Binomial Negativa con media `mean` y varianza = mean*disp (disp>=1)."""
    disp = max(1.0001, disp)
    p = 1.0 / disp
    r = mean * p / (1 - p)
    return rng.negative_binomial(r, p, size)

def corners_cards_model(df: pd.DataFrame, home: str, away: str,
                        as_of: Optional[pd.Timestamp] = None, sims: int = SIMS_V3,
                        seed: Optional[int] = RNG_SEED) -> dict:
    """
    Corners y tarjetas esperados = tasa a favor del equipo × tasa en contra del
    rival / media de liga, con ventaja de local. La dispersión (varianza/media)
    se estima de los datos reales de la liga: los corners están sobredispersos
    respecto a Poisson, por eso se usa Binomial Negativa.
    Devuelve {} si no hay muestra suficiente (no se inventan corners).
    """
    d = df if as_of is None else df[df["date"] < as_of]
    d_ok = d[d["HC"].notna() & d["AC"].notna()]
    if len(d_ok) < 100:
        return {}
    lg_h, lg_a = float(d_ok["HC"].mean()), float(d_ok["AC"].mean())
    cf_h, cc_h, n_h = _weighted_rate(d, home, "HC", "AC", as_of)
    cf_a, cc_a, n_a = _weighted_rate(d, away, "HC", "AC", as_of)
    if n_h < MIN_GAMES_CORNERS or n_a < MIN_GAMES_CORNERS or np.isnan(cf_h) or np.isnan(cf_a):
        return {}
    lg_avg = (lg_h + lg_a) / 2
    mu_h = max(1.5, (cf_h / lg_avg) * (cc_a / lg_avg) * lg_avg * (lg_h / lg_avg))
    mu_a = max(1.0, (cf_a / lg_avg) * (cc_h / lg_avg) * lg_avg * (lg_a / lg_avg))
    tot_series = d_ok["HC"] + d_ok["AC"]
    disp = float(tot_series.var() / tot_series.mean()) if tot_series.mean() > 0 else 1.5
    rng = np.random.default_rng(seed)
    ch, ca = _nb_sample(rng, mu_h, disp / 2 + 0.5, sims), _nb_sample(rng, mu_a, disp / 2 + 0.5, sims)
    tc = ch + ca
    out = {
        "corners_mu_h": round(mu_h, 2), "corners_mu_a": round(mu_a, 2),
        "corners_mu_total": round(mu_h + mu_a, 2),
        "corners_n_h": n_h, "corners_n_a": n_a,
        "corners_over": {str(l): round(float((tc > l).mean()), 4) for l in CORNER_LINES},
        "corners_mas_que": {"local": round(float((ch > ca).mean()), 4),
                            "empate": round(float((ch == ca).mean()), 4),
                            "visitante": round(float((ch < ca).mean()), 4)},
    }
    # Tarjetas (amarillas + rojas)
    d2 = d.copy()
    d2["CH"] = d2["HY"] + d2["HR"]; d2["CA"] = d2["AY"] + d2["AR"]
    d2_ok = d2[d2["CH"].notna() & d2["CA"].notna()]
    if len(d2_ok) >= 100:
        k_avg = float((d2_ok["CH"].mean() + d2_ok["CA"].mean()) / 2)
        kf_h, kc_h, kn_h = _weighted_rate(d2, home, "CH", "CA", as_of)
        kf_a, kc_a, kn_a = _weighted_rate(d2, away, "CH", "CA", as_of)
        if kn_h >= MIN_GAMES_CORNERS and kn_a >= MIN_GAMES_CORNERS and not np.isnan(kf_h) and not np.isnan(kf_a):
            km_h = max(0.3, (kf_h / k_avg) * (kc_a / k_avg) * k_avg)
            km_a = max(0.3, (kf_a / k_avg) * (kc_h / k_avg) * k_avg)
            kt = d2_ok["CH"] + d2_ok["CA"]
            kdisp = max(1.05, float(kt.var() / kt.mean())) if kt.mean() > 0 else 1.2
            kk = _nb_sample(rng, km_h, kdisp, sims) + _nb_sample(rng, km_a, kdisp, sims)
            out.update({"cards_mu_total": round(km_h + km_a, 2),
                        "cards_over": {str(l): round(float((kk > l).mean()), 4) for l in CARD_LINES}})
    return out

print("✅ Modelo de corners y tarjetas listo")
