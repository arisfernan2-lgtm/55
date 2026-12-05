# ══════════════════════════════════════════════════════════════════════════
# CELDA 43 — COMPARADOR DE EQUIPOS (todos los equipos activos, ratings comparables entre ligas)
# ══════════════════════════════════════════════════════════════════════════
def agregar_equipos(analisis: dict, history: pd.DataFrame, dias_activo=400) -> dict:
    """Guarda en el análisis la tabla de equipos (rating europeo + tendencias recientes) y los parámetros del modelo para que el
    panel pueda comparar cualquier par de equipos y estimar un cruce hipotético."""
    raw = fetch_ucl_raw(); ucl = alinear_nombres_ucl(raw, history)
    base = construir_base_europea(history, ucl); now = pd.Timestamp.now(tz="UTC")
    m = fit_europeo(base, now)
    if m is None:
        return analisis
    jugados = ucl.dropna(subset=["goals_h", "goals_a"]).assign(league_code="UCL")
    tdf = pd.concat([history, jugados[["date", "home", "away", "goals_h", "goals_a", "league_code"]]], ignore_index=True).sort_values("date")
    rec = base[base["date"] >= now - pd.Timedelta(days=dias_activo)]
    activos = pd.unique(pd.concat([rec["home"], rec["away"]]))
    nombres_liga = {**FDUK_LEAGUES, "UCL": "Champions League"}
    ultima = {}
    for lg in ("UCL",) + tuple(FDUK_LEAGUES):
        sub = rec[rec["league_code"] == lg]
        for t in pd.unique(pd.concat([sub["home"], sub["away"]])):
            ultima[t] = lg
    filas = []
    for t in activos:
        if t not in m["teams"]:
            continue
        j = m["teams"].get_loc(t)
        try:
            tr = team_trends(tdf, t, 10)
        except Exception:
            tr = {"n": 0}
        g = m["grupo"].get(t, "OTROS")
        filas.append({"equipo": t, "liga": nombres_liga.get(g, "Otras ligas"), "ataque": round(float(np.exp(m["att"][j])), 3),
                      "defensa": round(float(np.exp(-m["dfn"][j])), 3), "att_log": round(float(m["att"][j]), 4), "dfn_log": round(float(m["dfn"][j]), 4),
                      "soporte_muestra": round(float(min(1.0, m["neff"].iloc[j] / V4["soporte_n0"]) * 100), 0), **{k: v for k, v in tr.items()}})
    analisis["equipos"] = filas
    analisis["modelo_eu"] = {"mu": round(float(m["mu"]), 4), "hfa": round(float(m["hfa"]), 4), "mu_u": round(float(m["mu_u"]), 4), "rho": round(float(m["rho"]), 4)}
    print(f" 🆚 Comparador: {len(filas)} equipos disponibles")
    return analisis

print("✅ Comparador de equipos listo")
