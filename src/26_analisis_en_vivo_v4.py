# ══════════════════════════════════════════════════════════════════════════
# CELDA 27 — ANÁLISIS EN VIVO V4
# ══════════════════════════════════════════════════════════════════════════
def run_analysis_v4(history: Optional[pd.DataFrame] = None, fixtures: Optional[list] = None, codes=None) -> dict:
    history = history if history is not None else fetch_fduk_history(codes)
    fixtures = fixtures if fixtures is not None else fetch_fduk_fixtures(codes)
    if history.empty:
        return {"status": "SIN_HISTORICO"}
    now = pd.Timestamp.now(tz="UTC")
    print(f" 📚 Histórico: {len(history):,} partidos | Fixtures: {len(fixtures)}")
    models, matches, bets_all = {}, [], []
    for fx in fixtures:
        lg = fx["league_code"]
        dl = history[history["league_code"] == lg]
        if dl.empty:
            continue
        if lg not in models:
            models[lg] = fit_count_model(dl.sort_values("date"), now, shot_w=V4["shot_w"], with_rho=True, with_cov=True)
        m = models[lg]
        if m is None:
            continue
        lm_h, lm_a, nh, na = predict_lambdas_v4(m, [fx["home"]], [fx["away"]])
        # Mercado: probabilidades justas desde cuotas promedio de fixtures.csv
        avg = fx.get("odds_avg", {})
        o3 = np.array([[avg.get("1", np.nan), avg.get("X", np.nan), avg.get("2", np.nan)]], float)
        o2 = np.array([[avg.get("over_2.5", np.nan), avg.get("under_2.5", np.nan)]], float)
        f3, f2 = devig_odds(o3), devig_odds(o2)
        lk_h, lk_a, has = implied_lambdas_v4(f3[:, 0], f3[:, 2], f2[:, 0], m["rho"], lm_h, lm_a)
        lh, la = pool_lambdas(lm_h, lm_a, lk_h, lk_a, has)
        M = score_matrices(lh, la, m["rho"])
        Pm_arr = market_probs(score_matrices(lm_h, lm_a, m["rho"]))
        P_arr = blend_market_probs(market_probs(M), Pm_arr, f3, f2)
        P = {k: float(v[0]) for k, v in P_arr.items()}
        P_model = {k: float(v[0]) for k, v in Pm_arr.items()}
        ts = top_scores(M[0], 1)[0]
        conf = round(float(min(1.0, min(nh[0], na[0]) / V4["soporte_n0"]) * 100), 1)
        try:
            sdh, sda, cvv = team_loglam_sd(m, [fx["home"]], [fx["away"]])
            SD = {k: float(v[0]) for k, v in prob_sd_v4(lm_h, lm_a, m["rho"], sdh, sda, cvv).items()}
        except Exception:
            SD = {}
        cc = corners_cards_v4(dl, fx["home"], fx["away"], now)
        fair = {"1": f3[0, 0], "X": f3[0, 1], "2": f3[0, 2], "over_2.5": f2[0, 0], "under_2.5": f2[0, 1]}
        pk = {"1": "L", "X": "X", "2": "V", "over_2.5": "O25", "under_2.5": "U25"}
        lab = {"1": "1X2 Local", "X": "1X2 Empate", "2": "1X2 Visitante", "over_2.5": "Over 2.5", "under_2.5": "Under 2.5"}
        mbets = []
        for okey in ("1", "X", "2", "over_2.5", "under_2.5"):
            o_best, o_avg = fx["odds_best"].get(okey), avg.get(okey)
            if not o_avg or o_avg < MIN_ODDS or o_avg > MAX_ODDS:
                continue
            o_ref = o_best or o_avg
            p, p_m, fp = P[pk[okey]], P_model[pk[okey]], fair[okey]
            ev_best, ev_avg = (p * o_ref - 1) * 100, (p * o_avg - 1) * 100
            b = {"mercado": lab[okey], "cuota": round(o_ref, 2), "cuota_prom": round(o_avg, 2),
                 "prob_modelo": round(p, 4), "prob_modelo_puro": round(p_m, 4),
                 "prob_justa": None if np.isnan(fp) else round(float(fp), 4),
                 "edge_pts": None if np.isnan(fp) else round((p - fp) * 100, 1),
                 "ev_pct": round(ev_best, 2), "ev_prom_pct": round(ev_avg, 2),
                 "kelly_pct": kelly_pct(p, o_ref), "valor": bool(ev_best >= V4["min_ev_price"])}
            b["_ev"] = max(0.0, ev_best); b["_odds"] = o_ref; b["_fair_p"] = None if np.isnan(fp) else float(fp)
            score, riesgo = smart_score(b, conf)
            b["smart_score"], b["riesgo"] = score, riesgo
            sdp = SD.get(pk[okey])
            if sdp is not None:
                dec, mot = decidir_v4(conf, sdp, p_m, None if np.isnan(fp) else float(fp))
                b["sd_pts"] = round(sdp * 100, 1); b["decision"] = dec; b["motivos"] = mot
            mbets.append(b)
        tl, tv = team_trends(dl, fx["home"]), team_trends(dl, fx["away"])
        def _rt(team):
            if team in m["teams"]:
                i = m["teams"].get_loc(team)
                return {"ataque": round(float(np.exp(m["att"][i])), 2), "defensa": round(float(np.exp(-m["dfn"][i])), 2)}
            return {"ataque": None, "defensa": None}
        margen = (1 / o3).sum(axis=1) - 1
        mm = {"id": fx["match_id"], "fecha": fx["date"], "hora": fx["time"], "liga": fx["league"],
              "local": fx["home"], "visitante": fx["away"], "partido": f"{fx['home']} vs {fx['away']}",
              "rating": {"local": _rt(fx["home"]), "visitante": _rt(fx["away"])},
              "lambda_local": round(float(lh[0]), 4), "lambda_visit": round(float(la[0]), 4), "confianza": conf,
              "lm_local": round(float(lm_h[0]), 4), "lm_visit": round(float(lm_a[0]), 4), "rho": round(float(m["rho"]), 4),
              "prob_justa_mercado": {"local": None if np.isnan(f3[0, 0]) else round(float(f3[0, 0]), 4),
                                     "empate": None if np.isnan(f3[0, 1]) else round(float(f3[0, 1]), 4),
                                     "visitante": None if np.isnan(f3[0, 2]) else round(float(f3[0, 2]), 4),
                                     "o25": None if np.isnan(f2[0, 0]) else round(float(f2[0, 0]), 4)},
              "mercado_usado": bool(has[0]), "margen_1x2_pct": None if np.isnan(margen[0]) else round(float(margen[0]) * 100, 1),
              "prob": {"local": round(P["L"], 4), "empate": round(P["X"], 4), "visitante": round(P["V"], 4),
                       "o15": round(P["O15"], 4), "o25": round(P["O25"], 4), "o35": round(P["O35"], 4), "btts": round(P["BTTS"], 4),
                       "u25": round(P["U25"], 4), "x1": round(P["1X"], 4), "x2": round(P["X2"], 4), "d12": round(P["12"], 4),
                       "dnb_l": round(P["DNB_L"], 4), "dnb_v": round(P["DNB_V"], 4)},
              "prob_modelo_puro": {"local": round(P_model["L"], 4), "empate": round(P_model["X"], 4),
                                   "visitante": round(P_model["V"], 4), "o25": round(P_model["O25"], 4),
                                   "btts": round(P_model["BTTS"], 4)},
              "incert": {_UNC_OUT[k]: round(SD[k], 4) for k in _UNC_KEYS if k in SD},
              "marcador_top": f"{ts[0]} ({round(ts[1] * 100, 1)}%)",
              "corners": cc or {"estado": "DATOS INSUFICIENTES"},
              "tendencias": {"local": tl, "visitante": tv},
              "apuestas": [{k: v for k, v in b.items() if not k.startswith("_")} for b in mbets],
              "cuotas_value_engine": {"promedio": dict(avg), "mejor": dict(fx.get("odds_best", {}))}}
        matches.append(mm)
        for b in mbets:
            if b["valor"]:
                bets_all.append({**{k: v for k, v in b.items() if not k.startswith("_")}, "_smart_score": b["smart_score"],
                                 "Partido": mm["partido"], "Liga": mm["liga"], "fecha": mm["fecha"], "hora": mm["hora"]})
    top5 = diversify_top_picks(bets_all, top_n=TOP_N_PICKS)
    top5 = [{k: v for k, v in b.items() if not k.startswith("_")} for b in top5]
    print(f" ✅ {len(matches)} partidos | {len(bets_all)} con mejor precio ≥ {V4['min_ev_price']}% sobre la cuota justa")
    return {"status": "OK", "matches": matches, "bets": [{k: v for k, v in b.items() if not k.startswith("_")} for b in bets_all],
            "top5": top5, "ligas": league_table_stats(history).to_dict("records")}

print("✅ Análisis en vivo V4 listo")
