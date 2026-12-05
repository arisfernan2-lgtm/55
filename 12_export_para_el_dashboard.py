# ══════════════════════════════════════════════════════════════════════════
# CELDA 12 — EXPORT PARA EL DASHBOARD
# ══════════════════════════════════════════════════════════════════════════
def export_dashboard_json(df_matches, df_bets, top5, backtest_result=None, calibration_result=None,
                           path="/content/dashboard_v2_data.json"):
    bets_clean = []
    if not df_bets.empty:
        for _, r in df_bets.iterrows():
            row = {k: v for k, v in r.to_dict().items() if not str(k).startswith("_")}
            bets_clean.append(row)
    top5_clean = [{k: v for k, v in b.items() if not str(k).startswith("_")} for b in top5]

    stats = stats_from_db_v2(DB_PATH)

    payload = {
        "meta": {"fecha": datetime.now().strftime("%d/%m/%Y %H:%M"), "sims": SIMS, "min_ev": MIN_EV,
                  "corners_status": "MODELADO" if CORNERS_ENABLED else "DATOS INSUFICIENTES"},
        "matches": df_matches.to_dict("records") if not df_matches.empty else [],
        "bets": bets_clean,
        "top5": top5_clean,
        "performance": stats,
        "backtest": backtest_result or {"status": "NO_EJECUTADO"},
        "calibration": calibration_result or {"status": "NO_EJECUTADO"},
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, default=str, indent=2)
    print(f"💾 Exportado a {path}")
    try:
        from google.colab import files
        files.download(path)
    except ImportError:
        pass
    return payload

def stats_from_db_v2(db_path: str = DB_PATH) -> dict:
    con = sqlite3.connect(db_path)
    try:
        df = pd.read_sql_query("SELECT b.*, r.profit_units FROM bets b LEFT JOIN results r ON b.bet_id = r.bet_id", con)
    finally:
        con.close()
    if df.empty:
        return {"status": "SIN_DATOS"}
    closed = df[df["result"].isin(["WIN", "LOSS"])]
    if closed.empty:
        return {"status": "SOLO_PENDIENTES", "total_apuestas": int(len(df)), "pendientes": int(len(df))}
    total, wins = len(closed), int((closed["result"] == "WIN").sum())
    profit = round(float(closed["profit_units"].sum()), 2)
    return {
        "status": "OK", "total_cerradas": total, "pendientes": int((df["result"] == "PENDING").sum()),
        "wins": wins, "losses": total - wins, "winrate_%": round(wins / total * 100, 1),
        "profit_unidades": profit, "roi_%": round(profit / total * 100, 2),
        "cuota_media": round(float(closed["odds"].mean()), 2), "ev_medio_%": round(float(closed["ev_pct"].mean()), 2),
        "por_liga": closed.groupby("league")["profit_units"].sum().round(2).to_dict(),
        "por_mercado": closed.groupby("market")["profit_units"].sum().round(2).to_dict(),
        "bankroll_curve": closed.sort_values("placed_at")["profit_units"].cumsum().round(3).tolist(),
    }

print("✅ Export a dashboard listo")
