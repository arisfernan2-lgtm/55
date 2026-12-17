# ══════════════════════════════════════════════════════════════════════════
# CELDA 11 — MOTOR PRINCIPAL V2
# ══════════════════════════════════════════════════════════════════════════
def _mostrar(df: pd.DataFrame, titulo: str = ""):
    if titulo:
        print(f"\n{'═'*70}\n {titulo}\n{'═'*70}")
    if df is None or df.empty:
        print(" (sin datos)")
        return
    if EN_COLAB:
        display(data_table.DataTable(df, include_index=False))
    else:
        print(df.to_string(index=False))

def run_analysis_v2(save_to_db: bool = True, calibration_lookup=None):
    """
    Pipeline V2: Data -> Team -> Prediction -> Market -> Value -> Smart Ranking.
    calibration_lookup: dict opcional {rango_prob: factor 0-1} que sale del
    Calibration Engine; si es None, se usa factor=1.0 para todos (sin ajuste,
    aún acumulando datos — se indica en el export para que el dashboard lo
    muestre honestamente).
    """
    print("╔══════════════════════════════════════════════════════════════════════╗")
    print("║ SMART FOOTBALL BETTING ANALYTICS SYSTEM — V2                          ║")
    print("╚══════════════════════════════════════════════════════════════════════╝")
    print(f" 📅 {datetime.now().strftime('%d/%m/%Y %H:%M')}  |  Sims MC: {SIMS:,}  |  EV mínimo: {MIN_EV}%")

    all_matches, all_bets = [], []

    for league_id, cfg in LEAGUES.items():
        liga_name = cfg["name"]
        print(f"\n{'─'*60}\n 🏆 {liga_name}")
        time.sleep(1.3)

        df_hist = fetch_historical(league_id)
        if df_hist.empty:
            print("  ⚠️ Sin histórico, saltando"); continue
        scheduled = fetch_scheduled(league_id)
        if not scheduled:
            print("  ℹ️ Sin partidos programados esta semana"); continue

        odds_raw = fetch_odds(cfg["odds_key"]) if cfg.get("odds_key") else []
        elo_split = build_elo_split(df_hist)

        league_bet_count = 0
        for match in scheduled:
            home, away, fecha, hora = match["home"], match["away"], match["date"], match["time"]
            lh, la = compute_lambdas_v2(df_hist, home, away, elo_split)
            probs = simulate(lh, la)
            odds_lists = parse_all_odds(odds_raw, home, away) if odds_raw else {}
            fuzzy = odds_lists.pop("_fuzzy_match", False)
            odds_lists.pop("_evento", None)
            if odds_lists.pop("_ambiguo", False):   # más de un evento plausible: no se usan cuotas para recomendar
                print(f"   ⚠️ {home} vs {away}: evento ambiguo en la fuente de cuotas, se omiten sus cuotas")
                odds_lists = {}
            bets = detect_ev_bets_v2(probs, odds_lists)

            conf_h = team_confidence(df_hist, home)
            conf_a = team_confidence(df_hist, away)
            conf = round(min(conf_h, conf_a), 1)

            elo_h, elo_a = elo_split.get(home, {}).get("general", 1500), elo_split.get(away, {}).get("general", 1500)
            delta = elo_h - elo_a
            elo_lbl = "↑↑" if delta > 150 else ("↑" if delta > 50 else ("↓" if delta < -50 else ("↓↓" if delta < -150 else "≈")))

            partido = f"{home} vs {away}"
            for b in bets:
                cal_factor = 1.0
                if calibration_lookup:
                    cal_factor = calibration_lookup.get(b["Mercado"], 1.0)
                score, riesgo = smart_score(b, conf, cal_factor)
                b.update({"Fecha": fecha, "Liga": liga_name, "Partido": partido,
                           "_smart_score": score, "Smart Score": score, "Riesgo": riesgo})
                if fuzzy:
                    b["Riesgo"] = "🟡 Observar (match de equipo no exacto)"
                all_bets.append(b)
                league_bet_count += 1

            all_matches.append({
                "Fecha": fecha, "Hora": hora, "Liga": liga_name, "Partido": partido,
                "ELO H": int(elo_h), "ELO A": int(elo_a), "Δ ELO": elo_lbl,
                "λ H": lh, "λ A": la,
                "Local": f"{round(probs['L%']*100)}%", "Empate": f"{round(probs['X%']*100)}%",
                "Visitante": f"{round(probs['V%']*100)}%",
                "O1.5": f"{round(probs['O15']*100)}%", "O2.5": f"{round(probs['O25']*100)}%",
                "O3.5": f"{round(probs['O35']*100)}%", "BTTS": f"{round(probs['BTTS']*100)}%",
                "Score top": f"{probs['top_score']} ({round(probs['top_score_pct']*100,1)}%)",
                "Corners": probs["corners_status"],
                "EV+ bets": len([b for b in bets]) if bets else ("—" if not odds_lists else "sin EV"),
                "Confianza": f"{conf}%",
            })

            if save_to_db:
                try:
                    con = sqlite3.connect(DB_PATH)
                    cur = con.cursor()
                    cur.execute("""INSERT INTO predictions (match_id, created_at, lambda_h, lambda_a,
                                    elo_h, elo_a, raw_probs_json, top_score, top_score_pct)
                                    VALUES (?,?,?,?,?,?,?,?,?)""",
                                (match.get("match_id"), datetime.now().isoformat(), lh, la, elo_h, elo_a,
                                 json.dumps({k: v for k, v in probs.items() if isinstance(v, float)}),
                                 probs["top_score"], probs["top_score_pct"]))
                    pred_id = cur.lastrowid
                    for b in bets:
                        cur.execute("""INSERT INTO bets (pred_id, league, date, match, market, prob_model,
                                        prob_fair, edge, odds, ev_pct, kelly_pct, smart_score, risk_label, placed_at)
                                        VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                                    (pred_id, liga_name, fecha, partido, b["Mercado"], b["_prob_model"],
                                     b.get("_fair_p"), b.get("_ev"), b["_odds"], b["_ev"],
                                     float(b["Kelly %"].strip("%")), b["_smart_score"], b["Riesgo"],
                                     datetime.now().isoformat()))
                    con.commit(); con.close()
                except Exception as e:
                    print(f"  ⚠️ No se pudo guardar en DB: {e}")

        print(f"  ✅ {len(scheduled)} partidos | {league_bet_count} bets EV+")

    df_matches = pd.DataFrame(all_matches)
    df_bets = pd.DataFrame(all_bets)
    top5 = diversify_top_picks(all_bets, top_n=TOP_N_PICKS)

    _mostrar(df_matches, f"📊 TODOS LOS PARTIDOS — {len(all_matches)}")
    _mostrar(df_bets.drop(columns=[c for c in df_bets.columns if c.startswith("_")], errors="ignore") if not df_bets.empty else df_bets,
             f"🎯 OPORTUNIDADES EV+ — {len(all_bets)}")

    print(f"\n{'─'*70}\n 🏆 TOP {len(top5)} MEJORES OPORTUNIDADES SEGÚN EL MODELO\n{'─'*70}")
    if top5:
        for i, b in enumerate(top5, 1):
            print(f" #{i} {b['Partido']:<40} {b['Mercado']:<14} @ {b['_odds']:<6} "
                  f"Smart Score {b['_smart_score']:<6} {b['Riesgo']}")
    else:
        print(" ℹ️ Sin oportunidades que superen los filtros esta semana.")

    return df_matches, df_bets, top5
