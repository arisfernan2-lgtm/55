# ══════════════════════════════════════════════════════════════════════════
# CELDA 6 — VALUE ENGINE (fair odds quitando margen, EV, Kelly, edge real)
# ══════════════════════════════════════════════════════════════════════════
def fair_probs_multiway(odds_lists: Dict[str, List[float]], outcome_keys: List[str]) -> Dict[str, float]:
    """
    Quita el margen de la casa (overround) usando el PROMEDIO de cuotas
    disponibles entre bookmakers para cada resultado del mercado, y normaliza
    para que las probabilidades justas sumen 1. Esto es lo que el V1 no
    hacía: comparaba directo contra la implícita de una sola casa.
    """
    avg_odds = {}
    for k in outcome_keys:
        prices = [float(x) for x in odds_lists.get(k, []) if np.isfinite(x) and x > 1.0]
        if prices:
            avg_odds[k] = float(np.mean(prices))
    # Un mercado mutuamente excluyente solo es comparable si están todos sus lados.
    if len(outcome_keys) < 2 or any(k not in avg_odds for k in outcome_keys):
        return {}
    implied = {k: 1.0 / o for k, o in avg_odds.items()}
    total = sum(implied.values())
    if total <= 0:
        return {}
    return {k: v / total for k, v in implied.items()}

def best_odds(odds_lists: Dict[str, List[float]], key: str) -> float:
    prices = odds_lists.get(key, [])
    return max(prices) if prices else 0.0

def ev_pct(prob: float, odds: float) -> float:
    if odds < MIN_ODDS or odds > MAX_ODDS or prob <= 0:
        return 0.0
    return round(((prob * (odds - 1)) - (1 - prob)) * 100, 3)

def kelly_pct(prob: float, odds: float) -> float:
    if odds < MIN_ODDS or prob <= 0:
        return 0.0
    b = odds - 1.0
    f = max(0.0, (b * prob - (1 - prob)) / b)
    return round(min(f * KELLY_F * 100, MAX_KELLY), 3)

# Grupos de mercados para calcular fair odds correctamente (mutuamente excluyentes)
_MARKET_GROUPS = [["1", "X", "2"], ["over_1.5", "under_1.5"], ["over_2.5", "under_2.5"], ["btts_yes", "btts_no"]]

def detect_ev_bets_v2(probs: dict, odds_lists: Dict[str, List[float]]) -> List[dict]:
    fair_by_group = {}
    for group in _MARKET_GROUPS:
        fp = fair_probs_multiway(odds_lists, group)
        for k in group:
            if k in fp:
                fair_by_group[k] = fp[k]

    bets = []
    for odds_key, prob_key, label in MARKETS:
        o = best_odds(odds_lists, odds_key)
        p = probs.get(prob_key, 0.0)
        if o < MIN_ODDS or o > MAX_ODDS or p <= 0:
            continue
        fair_p = fair_by_group.get(odds_key)
        ev = ev_pct(p, o)
        if ev < MIN_EV:
            continue
        kel = kelly_pct(p, o)
        imp = round(100 / o, 2)
        edge_vs_fair = round((p - fair_p) * 100, 1) if fair_p is not None else None
        bets.append({
            "Mercado": label,
            "Prob. modelo": f"{round(p * 100, 1)}%",
            "Prob. impl.": f"{imp}%",
            "Prob. justa": f"{round(fair_p * 100, 1)}%" if fair_p is not None else "n/d",
            "Edge vs justa": f"{'+' if edge_vs_fair is not None and edge_vs_fair >= 0 else ''}{edge_vs_fair}%" if edge_vs_fair is not None else "n/d",
            "Cuota": o, "EV%": f"+{ev}%", "Kelly %": f"{kel}%",
            "_prob_model": p, "_ev": ev, "_fair_p": fair_p,
            "_edge_vs_fair_pct": edge_vs_fair, "_odds": o,
        })
    return sorted(bets, key=lambda x: x["_ev"], reverse=True)

print("✅ Value Engine listo")
