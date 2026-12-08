# ══════════════════════════════════════════════════════════════════════════
# CELDA 42 — ANÁLISIS DE LA CHAMPIONS Y UNIÓN CON EL PANEL
# ══════════════════════════════════════════════════════════════════════════
def analizar_ucl(history: pd.DataFrame, days_ahead=None) -> list:
    """Partidos de Champions de los próximos días, con el modelo europeo. No hay cuotas de Champions en football-data:
    se muestra el modelo solo (sin 'valor' de precio)."""
    days_ahead = days_ahead or DAYS_AHEAD
    raw = fetch_ucl_raw()
    if raw.empty:
        return []
    ucl = alinear_nombres_ucl(raw, history)
    base = construir_base_europea(history, ucl)
    now = pd.Timestamp.now(tz="UTC")
    fx = ucl[ucl["goals_h"].isna() & (ucl["date"] >= now.normalize()) & (ucl["date"] <= now.normalize() + pd.Timedelta(days=days_ahead))]
    if fx.empty:
        print(" ℹ️ Champions: no hay partidos en la ventana"); return []
    m = fit_europeo(base, now)
    if m is None:
        return []
    lh, la, nh, na = predecir_europeo(m, fx["home"].tolist(), fx["away"].tolist())
    M = score_matrices(lh, la, m["rho"]); P = market_probs(M)
    out = []
    for i, r in enumerate(fx.itertuples()):
        ts = top_scores(M[i], 1)[0]; conf = round(float(min(1.0, min(nh[i], na[i]) / V4["soporte_n0"]) * 100), 1)
        def rt(t):
            if t in m["teams"]:
                j = m["teams"].get_loc(t); return {"ataque": round(float(np.exp(m["att"][j])), 2), "defensa": round(float(np.exp(-m["dfn"][j])), 2)}
            return {"ataque": None, "defensa": None}
        tb = base.assign(HC=np.nan, AC=np.nan, HY=np.nan, AY=np.nan, HR=np.nan, AR=np.nan)
        try:
            tl, tv = team_trends(history, r.home), team_trends(history, r.away)       # con su liga doméstica: trae corners y tarjetas
            if not tl.get('n') and not tv.get('n'):
                tl, tv = team_trends(tb, r.home), team_trends(tb, r.away)
        except Exception:
            tl, tv = {"n": 0}, {"n": 0}
        pk = lambda k: round(float(P[k][i]), 4)
        out.append({"id": f"{r.comp}_{r.date.strftime('%Y%m%d')}_{r.home}_{r.away}", "fecha": r.date.strftime("%Y-%m-%d"),
                    "hora": (r.hora + " CET") if r.hora else "", "liga": ("Europa League" if r.comp == "UEL" else "Champions League"), "local": r.home, "visitante": r.away,
                    "partido": f"{r.home} vs {r.away}", "rating": {"local": rt(r.home), "visitante": rt(r.away)},
                    "lambda_local": round(float(lh[i]), 4), "lambda_visit": round(float(la[i]), 4), "confianza": conf,
                    "mercado_usado": False, "margen_1x2_pct": None,
                    "prob": {"local": pk("L"), "empate": pk("X"), "visitante": pk("V"), "o15": pk("O15"), "o25": pk("O25"), "o35": pk("O35"),
                             "btts": pk("BTTS"), "u25": pk("U25"), "x1": pk("1X"), "x2": pk("X2"), "d12": pk("12"), "dnb_l": pk("DNB_L"), "dnb_v": pk("DNB_V")},
                    "prob_modelo_puro": {"local": pk("L"), "empate": pk("X"), "visitante": pk("V"), "o25": pk("O25"), "btts": pk("BTTS")},
                    "marcador_top": f"{ts[0]} ({round(ts[1] * 100, 1)}%)", "corners": {"estado": "DATOS INSUFICIENTES"},
                    "tendencias": {"local": tl, "visitante": tv}, "apuestas": [],
                    "nota": ("Europa League" if r.comp == "UEL" else "Champions") + ": sin cuotas en football-data; solo modelo (liga conectada por partidos europeos)."})
    print(f" 🏆 Champions: {len(out)} partidos analizados (modelo con {m['n_matches']:,} partidos, {len(m['teams'])} equipos)")
    return out

def agregar_champions(analisis: dict, history: pd.DataFrame) -> dict:
    ucl = analizar_ucl(history)
    analisis["matches"] = sorted(analisis.get("matches", []) + ucl, key=lambda m: (m["fecha"], m["hora"]))
    return analisis

print("✅ Análisis de Champions listo")
