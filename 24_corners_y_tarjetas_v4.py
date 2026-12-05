# ══════════════════════════════════════════════════════════════════════════
# CELDA 25 — CORNERS Y TARJETAS V4 (mismo motor + Binomial Negativa exacta)
# ══════════════════════════════════════════════════════════════════════════
def count_distribution(mu_h, mu_a, k, lines, maxn=45):
    """Distribución EXACTA del total de eventos (corners/tarjetas) como convolución de
    dos Binomiales Negativas (media μ, dispersión k)."""
    # Extiende el soporte hasta cubrir al menos 99.9999% de cada distribución.
    qh = int(nbinom.ppf(0.999999, k, k / (k + mu_h)))
    qa = int(nbinom.ppf(0.999999, k, k / (k + mu_a)))
    maxn = min(250, max(int(maxn), qh, qa))
    x = np.arange(maxn + 1)
    ph = nbinom.pmf(x, k, k / (k + mu_h)); pa = nbinom.pmf(x, k, k / (k + mu_a))
    # Solo normaliza la pequeña cola residual que queda fuera del soporte adaptativo.
    ph /= ph.sum(); pa /= pa.sum()
    tot = np.convolve(ph, pa)
    over = {str(l): float(tot[int(np.floor(l)) + 1:].sum()) for l in lines}
    joint = ph[:, None] * pa[None, :]
    more = {"local": float(np.tril(joint, -1).sum()), "empate": float(np.trace(joint)),
            "visitante": float(np.triu(joint, 1).sum())}
    return over, more

def corners_cards_v4(dl: pd.DataFrame, home: str, away: str, ref_date=None):
    """Corners y tarjetas para un partido. Vacío si no hay muestra suficiente."""
    ref = ref_date if ref_date is not None else pd.Timestamp.now(tz="UTC")
    out = {}
    d = dl.copy()
    d["CH"] = d["HY"] + d["HR"]; d["CA"] = d["AY"] + d["AR"]
    mc = fit_count_model(d, ref, ("HC", "AC"), with_disp=True, min_matches=100)
    if mc is not None:
        mh, ma, nh, na = predict_lambdas_v4(mc, [home], [away])
        if min(nh[0], na[0]) >= 8:
            over, more = count_distribution(mh[0], ma[0], mc["k"], CORNER_LINES_V4)
            out.update({"corners_mu_h": round(float(mh[0]), 2), "corners_mu_a": round(float(ma[0]), 2),
                        "corners_mu_total": round(float(mh[0] + ma[0]), 2), "corners_over": {k: round(v, 4) for k, v in over.items()},
                        "corners_mas_que": {k: round(v, 4) for k, v in more.items()}, "corners_disp": round(mc["k"], 1)})
    mk = fit_count_model(d, ref, ("CH", "CA"), with_disp=True, min_matches=100)
    if mk is not None:
        kh, ka, nh, na = predict_lambdas_v4(mk, [home], [away])
        if min(nh[0], na[0]) >= 8:
            over, _ = count_distribution(kh[0], ka[0], mk["k"], CARD_LINES_V4)
            out.update({"cards_mu_total": round(float(kh[0] + ka[0]), 2), "cards_over": {k: round(v, 4) for k, v in over.items()}})
    return out

print("✅ Corners y tarjetas V4 listos")
