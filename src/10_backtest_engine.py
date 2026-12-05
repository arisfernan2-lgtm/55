# ══════════════════════════════════════════════════════════════════════════
# CELDA 10 — BACKTEST ENGINE (walk-forward, sin fuga temporal)
# ══════════════════════════════════════════════════════════════════════════
def run_walkforward_backtest(df_hist: pd.DataFrame, min_train_matches: int = 80,
                              odds_history: Optional[pd.DataFrame] = None) -> dict:
    """
    Recorre el histórico en orden cronológico. Para cada partido, construye
    ELO y lambdas usando SOLO partidos anteriores a su fecha (as_of_date) —
    así se evita la fuga temporal señalada en la auditoría (riesgo #10: el
    V1 usaba todo el histórico sin corte al calcular lambdas).

    odds_history (opcional): DataFrame con columnas [match_id, market, odds]
    de cuotas históricas reales. SIN este dato no se inventa rentabilidad —
    el backtest solo entrega calibración (Brier/Log Loss), no ROI, y lo dice
    explícitamente en el resultado (ver auditoría, sección 16: "Datos
    adicionales necesarios").
    """
    if df_hist.empty or len(df_hist) < min_train_matches + 10:
        return {"status": "SIN_DATOS", "mensaje": "Histórico insuficiente para backtesting."}

    df_sorted = df_hist.sort_values("date").reset_index(drop=True)
    records = []
    for i in range(min_train_matches, len(df_sorted)):
        row = df_sorted.iloc[i]
        as_of = row["date"]
        train = df_sorted.iloc[:i]
        elo_split = build_elo_split(train, as_of_date=None)  # train ya está cortado
        lh, la = compute_lambdas_v2(train, row["home"], row["away"], elo_split, as_of_date=None)
        probs = simulate(lh, la, seed=RNG_SEED)
        outcome_l = 1 if row["goals_h"] > row["goals_a"] else 0
        records.append({"match_id": row["match_id"], "date": as_of, "home": row["home"],
                         "away": row["away"], "prob_model": probs["L%"], "outcome": outcome_l})
    rec_df = pd.DataFrame(records)
    calib = compute_calibration(rec_df)

    result = {
        "status": "OK", "n_partidos_evaluados": len(rec_df),
        "calibracion": calib,
        "roi_disponible": False,
        "nota": ("ROI/rentabilidad de apuestas requiere histórico de cuotas reales "
                 "(The Odds API lo ofrece solo en su tier de pago 'historical-odds'). "
                 "Sin ese dato, este backtest mide únicamente si las probabilidades "
                 "del modelo (mercado 1X2 Local) estuvieron bien calibradas."),
    }
    if odds_history is not None and not odds_history.empty:
        merged = rec_df.merge(odds_history, on="match_id", how="inner")
        if not merged.empty:
            merged["ev"] = merged.apply(lambda r: ev_pct(r["prob_model"], r["odds"]), axis=1)
            merged["kelly"] = merged.apply(lambda r: kelly_pct(r["prob_model"], r["odds"]), axis=1)
            value_bets = merged[merged["ev"] >= MIN_EV].copy()
            value_bets["profit"] = np.where(value_bets["outcome"] == 1,
                                             (value_bets["odds"] - 1) * (value_bets["kelly"] / 100),
                                             -1 * (value_bets["kelly"] / 100))
            bankroll_curve = value_bets["profit"].cumsum()
            drawdown = (bankroll_curve.cummax() - bankroll_curve).max() if not bankroll_curve.empty else 0
            result.update({
                "roi_disponible": True,
                "n_apuestas": int(len(value_bets)),
                "winrate_%": round(float((value_bets["outcome"] == 1).mean() * 100), 1) if len(value_bets) else 0,
                "profit_unidades": round(float(value_bets["profit"].sum()), 3),
                "roi_%": round(float(value_bets["profit"].sum() / max(1, len(value_bets)) * 100), 2),
                "max_drawdown": round(float(drawdown), 3),
            })
    return result

print("✅ Backtest Engine listo")
