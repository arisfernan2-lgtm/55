# ══════════════════════════════════════════════════════════════════════════
# CELDA 19 — BACKTEST V3 (walk-forward con CUOTAS HISTÓRICAS REALES)
# ══════════════════════════════════════════════════════════════════════════
def run_backtest_v3(history: pd.DataFrame, league_codes=None, min_train: int = 120,
                    sims: int = 20_000, max_matches_per_league: int = 400) -> dict:
    """
    Walk-forward por liga: para cada partido, ELO y lambdas con SOLO partidos
    anteriores. Apuesta (stake plano de 1 unidad) cuando EV ≥ MIN_EV contra la
    cuota PROMEDIO del mercado (más realista que la máxima). Evalúa 1X2,
    Over/Under 2.5, y calibración (Brier) de O2.5 / BTTS / Local / O9.5 corners.
    Un ROI positivo en pocas apuestas NO es evidencia: mira n_apuestas y la
    calibración antes de confiar.
    """
    league_codes = league_codes or history["league_code"].unique()
    bets, calib = [], {"Local": [], "Over 2.5": [], "BTTS": [], "Corners O9.5": []}
    for lg in league_codes:
        dl = history[history["league_code"] == lg].sort_values("date").reset_index(drop=True)
        if len(dl) < min_train + 30:
            continue
        gen, hr, ar = {}, {}, {}
        start = max(min_train, len(dl) - max_matches_per_league)
        for i in range(len(dl)):
            r = dl.iloc[i]
            if i >= start:
                train = dl.iloc[:i]
                es = {r["home"]: {"home": hr.get(r["home"], 1500.0), "general": gen.get(r["home"], 1500.0)},
                      r["away"]: {"away": ar.get(r["away"], 1500.0), "general": gen.get(r["away"], 1500.0)}}
                lh, la = compute_lambdas_v2(train, r["home"], r["away"], es)
                p = simulate(lh, la, sims=sims, seed=7)
                res = "1" if r["goals_h"] > r["goals_a"] else ("X" if r["goals_h"] == r["goals_a"] else "2")
                tg = r["goals_h"] + r["goals_a"]
                calib["Local"].append((p["L%"], int(res == "1")))
                calib["Over 2.5"].append((p["O25"], int(tg > 2.5)))
                calib["BTTS"].append((p["BTTS"], int(r["goals_h"] > 0 and r["goals_a"] > 0)))
                cc = corners_cards_model(train, r["home"], r["away"], sims=8_000, seed=7)
                if cc and pd.notna(r["HC"]) and pd.notna(r["AC"]):
                    calib["Corners O9.5"].append((cc["corners_over"]["9.5"], int(r["HC"] + r["AC"] > 9.5)))
                for okey, pkey, lab, won in [
                    ("H", "L%", "1X2 Local", res == "1"), ("D", "X%", "1X2 Empate", res == "X"),
                    ("A", "V%", "1X2 Visitante", res == "2"),
                    (">2.5", "O25", "Over 2.5", tg > 2.5), ("<2.5", "U25", "Under 2.5", tg < 2.5)]:
                    col = f"Avg{okey}" if okey in "HDA" else f"Avg{okey}"
                    odds = r.get(col)
                    if pd.isna(odds) or odds < MIN_ODDS or odds > MAX_ODDS:
                        continue
                    ev = ev_pct(p[pkey], float(odds))
                    if ev >= MIN_EV:
                        bets.append({"liga": lg, "fecha": str(r["date"].date()), "mercado": lab,
                                     "prob": p[pkey], "cuota": float(odds), "ev": ev,
                                     "ganada": bool(won),
                                     "profit": (float(odds) - 1) if won else -1.0})
            # actualizar ELO incremental (mismo criterio que build_elo_split)
            g = {r["home"]: gen.get(r["home"], 1500.0), r["away"]: gen.get(r["away"], 1500.0)}
            g = elo_update(g, r["home"], r["away"], r["goals_h"], r["goals_a"])
            gen[r["home"]], gen[r["away"]] = g[r["home"]], g[r["away"]]
            t1 = elo_update({r["home"]: hr.get(r["home"], 1500.0), r["away"]: 1500.0},
                            r["home"], r["away"], r["goals_h"], r["goals_a"])
            hr[r["home"]] = t1[r["home"]]
            t2 = elo_update({r["home"]: 1500.0, r["away"]: ar.get(r["away"], 1500.0)},
                            r["home"], r["away"], r["goals_h"], r["goals_a"])
            ar[r["away"]] = t2[r["away"]]
        print(f"  ✔ backtest {FDUK_LEAGUES.get(lg, lg)}")
    out = {"status": "OK", "stake": "plano 1u", "cuota_usada": "promedio de mercado (AvgH/AvgD/AvgA/Avg>2.5/Avg<2.5)"}
    bdf = pd.DataFrame(bets)
    if bdf.empty:
        out.update({"n_apuestas": 0, "nota": "El modelo no encontró apuestas con EV suficiente en el periodo."})
    else:
        curve = bdf.sort_values("fecha")["profit"].cumsum()
        dd = float((curve.cummax() - curve).max())
        def agg(g): return {"n": int(len(g)), "winrate": round(float(g["ganada"].mean() * 100), 1),
                            "profit": round(float(g["profit"].sum()), 2),
                            "roi": round(float(g["profit"].sum() / len(g) * 100), 1)}
        out.update({"n_apuestas": int(len(bdf)), **agg(bdf), "max_drawdown": round(dd, 2),
                    "curva": [round(float(x), 2) for x in curve.tolist()],
                    "por_mercado": {m: agg(g) for m, g in bdf.groupby("mercado")},
                    "por_liga": {FDUK_LEAGUES.get(l, l): agg(g) for l, g in bdf.groupby("liga")}})
    cal = {}
    for name, pairs in calib.items():
        if len(pairs) >= 50:
            rec = pd.DataFrame(pairs, columns=["prob_model", "outcome"])
            c = compute_calibration(rec, n_buckets=8)
            cal[name] = {"brier": c["brier_score"], "n": c["n_total"], "buckets": c["buckets"]}
    out["calibracion"] = cal
    out["advertencia"] = ("Con pocas apuestas el ROI es ruido. Un modelo bien calibrado "
                          "(predicho ≈ real por rango) es condición necesaria, no suficiente.")
    return out

print("✅ Backtest V3 listo")
