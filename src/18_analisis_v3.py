# ══════════════════════════════════════════════════════════════════════════
# CELDA 18 — ANÁLISIS V3 (goles + corners + tarjetas + tendencias + EV con
# cuotas reales de 1X2 y Over/Under 2.5)
# ══════════════════════════════════════════════════════════════════════════
_V3_MARKETS = [("1", "L%", "1X2 Local"), ("X", "X%", "1X2 Empate"), ("2", "V%", "1X2 Visitante"),
               ("over_2.5", "O25", "Over 2.5"), ("under_2.5", "U25", "Under 2.5")]

def _fair_from_avg(avg: dict) -> dict:
    """Probabilidad justa (sin margen) a partir de cuotas promedio del mercado."""
    out = {}
    for group in (["1", "X", "2"], ["over_2.5", "under_2.5"]):
        imp = {k: 1 / avg[k] for k in group if k in avg}
        if len(imp) == len(group):
            s = sum(imp.values())
            out.update({k: v / s for k, v in imp.items()})
    return out

def run_analysis_v3(history: Optional[pd.DataFrame] = None, fixtures: Optional[list] = None,
                    codes=None) -> dict:
    history = history if history is not None else fetch_fduk_history(codes)
    fixtures = fixtures if fixtures is not None else fetch_fduk_fixtures(codes)
    if history.empty:
        return {"status": "SIN_HISTORICO"}
    print(f" 📚 Histórico: {len(history):,} partidos | Fixtures: {len(fixtures)}")
    matches, bets_all = [], []
    elo_cache = {}
    for fx in fixtures:
        lg = fx["league_code"]
        dh = history[history["league_code"] == lg]
        if dh.empty or fx["home"] not in set(dh["home"]) | set(dh["away"]) \
                or fx["away"] not in set(dh["home"]) | set(dh["away"]):
            continue
        if lg not in elo_cache:
            elo_cache[lg] = build_elo_split(dh)
        elo = elo_cache[lg]
        lh, la = compute_lambdas_v2(dh, fx["home"], fx["away"], elo)
        probs = simulate(lh, la)
        cc = corners_cards_model(dh, fx["home"], fx["away"])
        conf = round(min(team_confidence(dh, fx["home"]), team_confidence(dh, fx["away"])), 1)
        fair = _fair_from_avg(fx["odds_avg"])
        mbets = []
        for okey, pkey, label in _V3_MARKETS:
            o = fx["odds_best"].get(okey)
            p = probs.get(pkey, 0)
            if not o or o < MIN_ODDS or o > MAX_ODDS or p <= 0:
                continue
            ev = ev_pct(p, o)
            fp = fair.get(okey)
            b = {"mercado": label, "prob_modelo": round(p, 4), "cuota": round(o, 2),
                 "prob_justa": round(fp, 4) if fp else None,
                 "edge_pts": round((p - fp) * 100, 1) if fp else None,
                 "ev_pct": round(ev, 2), "kelly_pct": kelly_pct(p, o),
                 "valor": bool(ev >= MIN_EV)}
            b["_ev"], b["_odds"], b["_fair_p"] = ev, o, fp
            score, riesgo = smart_score(b, conf)
            b["smart_score"], b["riesgo"] = score, riesgo
            mbets.append(b)
        m = {
            "id": fx["match_id"], "fecha": fx["date"], "hora": fx["time"], "liga": fx["league"],
            "local": fx["home"], "visitante": fx["away"], "partido": f"{fx['home']} vs {fx['away']}",
            "elo_local": int(elo.get(fx["home"], {}).get("general", 1500)),
            "elo_visit": int(elo.get(fx["away"], {}).get("general", 1500)),
            "lambda_local": lh, "lambda_visit": la, "confianza": conf,
            "prob": {"local": round(probs["L%"], 4), "empate": round(probs["X%"], 4),
                     "visitante": round(probs["V%"], 4), "o15": round(probs["O15"], 4),
                     "o25": round(probs["O25"], 4), "o35": round(probs["O35"], 4),
                     "btts": round(probs["BTTS"], 4)},
            "marcador_top": f"{probs['top_score']} ({round(probs['top_score_pct']*100,1)}%)",
            "corners": cc or {"estado": "DATOS INSUFICIENTES"},
            "tendencias": {"local": team_trends(dh, fx["home"]), "visitante": team_trends(dh, fx["away"])},
            "apuestas": [{k: v for k, v in b.items() if not k.startswith("_")} for b in mbets],
        }
        matches.append(m)
        for b in mbets:
            if b["valor"]:
                bets_all.append({**{k: v for k, v in b.items() if not k.startswith("_")},
                                 "_smart_score": b["smart_score"], "Partido": m["partido"], "Liga": m["liga"],
                                 "fecha": m["fecha"], "hora": m["hora"]})
    top5 = diversify_top_picks(bets_all, top_n=TOP_N_PICKS)
    top5 = [{k: v for k, v in b.items() if not k.startswith("_")} for b in top5]
    print(f" ✅ {len(matches)} partidos analizados | {len(bets_all)} apuestas con EV ≥ {MIN_EV}%")
    return {"status": "OK", "matches": matches, "bets": [{k: v for k, v in b.items() if not k.startswith("_")} for b in bets_all],
            "top5": top5, "ligas": league_table_stats(history).to_dict("records")}

print("✅ Análisis V3 listo")
