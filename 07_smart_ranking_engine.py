# ══════════════════════════════════════════════════════════════════════════
# CELDA 7 — SMART RANKING ENGINE (Smart Score + diversificación del Top 5)
# ══════════════════════════════════════════════════════════════════════════
def smart_score(bet: dict, confianza_pct: float, calibration_factor: float = 1.0) -> Tuple[float, str]:
    """
    Smart Score 0-100 (ver auditoría sección 6). calibration_factor viene del
    Calibration Engine (1.0 = sin ajuste todavía, <1 si el modelo ha sido
    optimista en ese rango de probabilidad históricamente).
    Devuelve (score, nivel_riesgo).
    """
    edge = bet.get("_edge_vs_fair_pct")
    edge = 0.0 if edge is None else float(edge)
    ev = float(bet.get("_ev", 0.0))
    edge_norm = min(max(edge, 0), 15) / 15
    ev_norm = min(max(ev, 0), 15) / 15
    conf_norm = confianza_pct / 100

    w = SMART_SCORE_WEIGHTS
    raw = (w["edge"] * edge_norm + w["ev"] * ev_norm + w["confianza"] * conf_norm
           + w["calibracion"] * calibration_factor)

    penal = 0.0
    if bet.get("_odds", 0) > 4.0:
        penal += SMART_SCORE_PENALTIES["cuota_alta"]
    if confianza_pct < 40:
        penal += SMART_SCORE_PENALTIES["baja_confianza"]
    if bet.get("_fair_p") is None:
        penal += SMART_SCORE_PENALTIES["fair_odds_mismatch"]
        edge_norm = 0.0

    score = round(max(0.0, min(1.0, raw - penal)) * 100, 1)
    if score >= 70:
        riesgo = "⭐ Fuerte"
    elif score >= 55:
        riesgo = "🟢 Buena"
    elif score >= 40:
        riesgo = "🟡 Observar"
    else:
        riesgo = "🔴 Evitar"
    return score, riesgo

def diversify_top_picks(bets: List[dict], top_n: int = TOP_N_PICKS,
                         max_same_match: int = MAX_PICKS_SAME_MATCH,
                         max_same_league: int = MAX_PICKS_SAME_LEAGUE) -> List[dict]:
    """
    Evita que el Top 5 quede concentrado en el mismo partido o la misma liga
    (pedido explícito: no 5 picks tipo Over/BTTS de partidos parecidos).
    """
    bets_sorted = sorted(bets, key=lambda b: b.get("_smart_score", 0), reverse=True)
    picked, count_match, count_league = [], {}, {}
    for b in bets_sorted:
        if len(picked) >= top_n:
            break
        m, l = b.get("Partido"), b.get("Liga")
        if count_match.get(m, 0) >= max_same_match:
            continue
        if count_league.get(l, 0) >= max_same_league:
            continue
        picked.append(b)
        count_match[m] = count_match.get(m, 0) + 1
        count_league[l] = count_league.get(l, 0) + 1
    return picked

print("✅ Smart Ranking Engine listo")
