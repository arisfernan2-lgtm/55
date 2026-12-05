# ══════════════════════════════════════════════════════════════════════════
# CELDA 5 — PREDICTION ENGINE (Monte Carlo + Dixon-Coles, corners marcados)
# ══════════════════════════════════════════════════════════════════════════
def simulate(lh: float, la: float, rho: float = DC_RHO, sims: int = SIMS,
             seed: Optional[int] = RNG_SEED) -> dict:
    rng = np.random.default_rng(seed)
    g_h = rng.poisson(lh, sims)
    g_a = rng.poisson(la, sims)
    t_g = g_h + g_a
    w = np.ones(sims, dtype=np.float64)
    w[(g_h == 0) & (g_a == 0)] *= max(1e-9, 1 - lh * la * rho)
    w[(g_h == 0) & (g_a == 1)] *= max(1e-9, 1 + lh * rho)
    w[(g_h == 1) & (g_a == 0)] *= max(1e-9, 1 + la * rho)
    w[(g_h == 1) & (g_a == 1)] *= max(1e-9, 1 - rho)
    w /= w.sum()

    def wp(mask): return float(np.dot(w, mask.astype(np.float64)))

    pares = [(0,0),(1,0),(0,1),(1,1),(2,0),(0,2),(2,1),(1,2),(2,2),(3,0),(3,1),(0,3)]
    scores = {f"{h}-{a}": wp((g_h == h) & (g_a == a)) for h, a in pares}
    top = max(scores, key=scores.get)

    out = {
        "L%": wp(g_h > g_a), "X%": wp(g_h == g_a), "V%": wp(g_h < g_a),
        "O15": wp(t_g > 1.5), "U15": wp(t_g <= 1.5),
        "O25": wp(t_g > 2.5), "U25": wp(t_g <= 2.5),
        "O35": wp(t_g > 3.5), "U35": wp(t_g <= 3.5),
        "BTTS": wp((g_h > 0) & (g_a > 0)), "BTTS_NO": wp(~((g_h > 0) & (g_a > 0))),
        "scores": scores, "top_score": top, "top_score_pct": scores[top],
        "lh": lh, "la": la,
    }
    if CORNERS_ENABLED:
        # Solo se activa cuando exista un modelo de corners ajustado contra datos
        # reales (ver auditoría, sección 16). Mientras tanto NO se inventa.
        out["corners_status"] = "MODELADO"
    else:
        out["corners_status"] = "DATOS INSUFICIENTES"
    return out

print("✅ Prediction Engine listo")
