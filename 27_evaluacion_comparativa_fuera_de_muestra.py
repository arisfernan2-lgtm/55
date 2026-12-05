# ══════════════════════════════════════════════════════════════════════════
# CELDA 28 — EVALUACIÓN COMPARATIVA FUERA DE MUESTRA (V3 vs V4 vs mercado)
# ══════════════════════════════════════════════════════════════════════════
def _ll_bin(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6); y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))

def simulate_bets_v4(P, d, thr=3.0, which="avg"):
    """Apuesta plana de 1u a cada selección con EV ≥ thr% según P, contra la cuota promedio ('avg')
    o la máxima histórica ('max') de football-data. La máxima no garantiza que esa cuota estuviera disponible para ti. Devuelve (n, ROI%, acierto%)."""
    y = _outcome_arrays(d)
    won = {"L": y["res"] == 0, "X": y["res"] == 1, "V": y["res"] == 2, "O25": y["tg"] > 2.5, "U25": y["tg"] < 2.5}
    cols = {"L": ("AvgH", "MaxH"), "X": ("AvgD", "MaxD"), "V": ("AvgA", "MaxA"),
            "O25": ("Avg>2.5", "Max>2.5"), "U25": ("Avg<2.5", "Max<2.5")}
    n = 0; prof = 0.0; ws = 0
    for k, (ca, cm) in cols.items():
        o = pd.to_numeric(d[ca if which == "avg" else cm], errors="coerce").to_numpy(float)
        pk = np.asarray(P[k]) if k in P else 1 - np.asarray(P["O25"])
        sel = ((pk * o - 1) * 100 >= thr) & (o >= MIN_ODDS) & (o <= MAX_ODDS) & ~np.isnan(o)
        n += int(sel.sum()); prof += float(np.where(won[k][sel], o[sel] - 1, -1).sum()); ws += int(won[k][sel].sum())
    return n, (prof / n * 100 if n else None), (ws / n * 100 if n else None)

def evaluate_models_v4(hist: pd.DataFrame, test_start=None, test_end=None, with_v3: bool = True,
                       sims_v3: int = 40_000, step_counts: int = 3) -> dict:
    """
    Compara FUERA DE MUESTRA (sin fuga temporal) sobre los mismos partidos:
      · frecuencias fijas (referencia tonta) · modelo V3 actual · V4 solo modelo ·
        V4 con el peso de mercado configurado (V4['pool_a']) · mercado (cuotas sin margen)
    Métricas: log loss (menor = mejor), RPS y Brier. Incluye corners/tarjetas y simulación de apuestas.
    """
    need = ["AvgH", "AvgD", "AvgA", "Avg>2.5", "Avg<2.5"]
    tmax = hist["date"].max()
    ts = test_start if test_start is not None else tmax - pd.Timedelta(days=730)
    te = test_end if test_end is not None else tmax + pd.Timedelta(days=1)
    print(f" 🧪 Test: {ts.date()} → {te.date()}")
    pred = wf_predict_v4(hist, ts, te)
    if pred.empty:
        return {"status": "SIN_DATOS"}
    d = hist.loc[pred.index]
    ok = d[need].notna().all(axis=1) & (pred["neff"] >= 8)
    pred, d = pred[ok], d[ok]
    n = len(d)
    print(f" 🧪 {n:,} partidos de prueba")
    train = hist[hist["date"] < ts]
    ytr = _outcome_arrays(train)
    fr = {"L": (ytr["res"] == 0).mean(), "X": (ytr["res"] == 1).mean(), "V": (ytr["res"] == 2).mean(),
          "O15": (ytr["tg"] > 1.5).mean(), "O25": (ytr["tg"] > 2.5).mean(), "O35": (ytr["tg"] > 3.5).mean(), "BTTS": ytr["btts"].mean()}
    models = {"Frecuencias fijas": {k: np.full(n, v) for k, v in fr.items()}}
    if with_v3:
        b = baseline_v3_predictions(hist, ts, te, sims=sims_v3, warmup_from=hist["date"].min()).reindex(d.index)
        if b.notna().all().all():
            models["V3 actual"] = {k: b[k].to_numpy() for k in b.columns}
    models["V4 solo modelo"], _ = build_probs_v4(pred, d, use_market=False)
    models[f"V4 con mercado (a={V4['pool_a']})"], _ = build_probs_v4(pred, d, a=V4["pool_a"])
    comp = {}
    for name, P in models.items():
        r = eval_probs_v4(P, d); comp[name] = {k: r[k] for k in r if k != "n"}
    f3 = devig_odds(odds_matrix(d, ["AvgH", "AvgD", "AvgA"])); f2 = devig_odds(odds_matrix(d, ["Avg>2.5", "Avg<2.5"]))
    Pmk = {"L": f3[:, 0], "X": f3[:, 1], "V": f3[:, 2], "O25": f2[:, 0], "O15": np.full(n, .77), "O35": np.full(n, .3), "BTTS": np.full(n, .5)}
    rm = eval_probs_v4(Pmk, d)
    comp["Mercado (cuotas sin margen)"] = {k: (rm[k] if k in ("logloss_1x2", "rps", "logloss_O25", "brier_O25") else None) for k in rm if k != "n"}

    # Corners y tarjetas contra la frecuencia por liga del periodo de entrenamiento
    extra = {}
    for etiqueta, ycols, lines in (("corners", ("HC", "AC"), CORNER_LINES_V4), ("tarjetas", ("CH", "CA"), CARD_LINES_V4)):
        hh = hist if ycols[0] in hist.columns else hist.assign(CH=hist["HY"] + hist["HR"], CA=hist["AY"] + hist["AR"])
        hh = hh.assign(CH=hh["HY"] + hh["HR"], CA=hh["AY"] + hh["AR"]) if etiqueta == "tarjetas" else hh
        pc = wf_predict_counts_v4(hh, ts, te, ycols, step=step_counts)
        if pc.empty:
            continue
        pc = pc[pc["neff"] >= 8]
        dd = hh.loc[pc.index].dropna(subset=list(ycols)); pc = pc.loc[dd.index]
        tot = (dd[ycols[0]] + dd[ycols[1]]).to_numpy()
        trn = hh[hh["date"] < ts].dropna(subset=list(ycols)); trn = trn.assign(t=trn[ycols[0]] + trn[ycols[1]])
        filas = {}
        for line in lines:
            yv = (tot > line).astype(float)
            p4 = np.array([count_distribution(r.mu_h, r.mu_a, r.k, [line])[0][str(line)] for r in pc.itertuples()])
            frq = trn.groupby("league_code")["t"].apply(lambda s: (s > line).mean())
            pn = dd["league_code"].map(frq).to_numpy(float)
            filas[f"Over {line}"] = {"frecuencia_liga": round(_ll_bin(pn, yv), 4), "V4": round(_ll_bin(p4, yv), 4)}
        extra[etiqueta] = {"n": int(len(dd)), "logloss": filas}
    # Simulación de apuestas
    apuestas = []
    for name, P in models.items():
        if name == "Frecuencias fijas":
            continue
        for thr in (3.0, 5.0):
            for which, etq in (("avg", "cuota promedio"), ("max", "mejor cuota")):
                nb, roi, wr = simulate_bets_v4(P, d, thr, which)
                apuestas.append({"modelo": name, "regla": f"EV ≥ {thr:g}%", "cuota": etq, "n": nb,
                                 "roi": None if roi is None else round(roi, 1), "acierto": None if wr is None else round(wr, 1)})
    ref = pd.to_numeric(d["AvgH"], errors="coerce").to_numpy(float); yy = _outcome_arrays(d)
    ref_roi = float(np.where(yy["res"] == 0, ref - 1, -1).mean() * 100)
    return {"status": "OK", "periodo": [str(ts.date()), str(te.date())], "n_partidos": int(n),
            "goles": comp, **extra, "apuestas": apuestas, "ref_local_roi": round(ref_roi, 1),
            "margen_medio_1x2_pct": round(float(((1 / odds_matrix(d, ["AvgH", "AvgD", "AvgA"])).sum(1) - 1).mean() * 100), 1),
            "params": {k: V4[k] for k in ("xi", "reg", "shot_w", "pool_a")}}

def export_dashboard_v4(analysis: dict, comparacion: Optional[dict] = None, path: str = "/content/dashboard_v4_data.json"):
    payload = {
        "meta": {"version": 4, "generado": datetime.now().strftime("%d/%m/%Y %H:%M"), "fuentes": ["football-data.co.uk"],
                 "motor": "Dixon-Coles por máxima verosimilitud + matriz exacta", "min_ev_price": V4["min_ev_price"],
                 "pool_a": V4["pool_a"], "ventana_tendencias": TREND_WINDOW, "ligas": list(FDUK_LEAGUES.values())},
        "matches": analysis.get("matches", []), "bets": analysis.get("bets", []),
        "top5": analysis.get("top5", []), "ligas": analysis.get("ligas", []),
        "equipos": analysis.get("equipos", []), "motor55": analysis.get("motor55"), "arbitros": analysis.get("arbitros", []), "tendencias": analysis.get("tendencias"), "peso_mercado": analysis.get("peso_mercado"), "parametros": analysis.get("parametros"), "calibracion": analysis.get("calibracion"), "validacion": analysis.get("validacion"), "equipos_sel": analysis.get("equipos_sel", []), "modelo_sel": analysis.get("modelo_sel"), "validacion_sel": analysis.get("validacion_sel"), "modelo_eu": analysis.get("modelo_eu"), "consejos": analysis.get("consejos", []), "registro": analysis.get("registro"), "resultados": analysis.get("resultados", []),
        "backtest": {"status": "OK", "n_apuestas": 0, "comparacion": comparacion,
                     "nota": "Sin comparación: corre evaluate_models_v4(hist)."} if comparacion else {"status": "NO_EJECUTADO"},
    }
    def _dflt(o):
        return float(o) if isinstance(o, (np.floating, np.integer)) else str(o)
    txt = json.dumps(payload, ensure_ascii=False, default=_dflt)
    txt = txt.replace(": NaN", ": null").replace("[NaN", "[null").replace(", NaN", ", null")
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(txt)
    print(f"💾 Exportado a {path}")
    try:
        from google.colab import files
        files.download(path)
    except ImportError:
        pass
    return payload

print("✅ Evaluación comparativa y export V4 listos")
