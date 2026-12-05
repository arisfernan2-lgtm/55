# ══════════════════════════════════════════════════════════════════════════
# CELDA 59 — ÁRBITROS: cuántas tarjetas pita cada uno (histórico de football-data.co.uk, columna Referee)
# ══════════════════════════════════════════════════════════════════════════
# Factor = (tarjetas del árbitro + k·media de la liga) / ((partidos + k)·media de la liga): contracción empírica de Bayes
# (con pocos partidos el factor se queda cerca de 1). El panel deja elegir quién pita y ajusta las líneas de tarjetas.
def agregar_arbitros(analisis, hist, min_n=6, k=10, dias=1100):
    if "Referee" not in hist.columns or hist["Referee"].notna().sum() == 0:
        analisis["arbitros"] = []; print(" ⚠ El histórico no trae árbitros: nada que calcular"); return analisis
    h = hist[hist["Referee"].notna() & hist["HY"].notna() & hist["AY"].notna()].copy()
    h["Referee"] = h["Referee"].astype(str).str.strip()
    h["tj"] = h["HY"].fillna(0) + h["AY"].fillna(0) + h["HR"].fillna(0) + h["AR"].fillna(0)
    h = h[h["date"] >= h["date"].max() - pd.Timedelta(days=dias)]
    out = []
    for lg, dl in h.groupby("league_code"):
        mu = float(dl["tj"].mean())
        if not mu > 0:
            continue
        for ref, g in dl.groupby("Referee"):
            n = len(g)
            if n < min_n or ref in ("", "nan"):
                continue
            s = float(g["tj"].sum())
            out.append({"nombre": ref, "liga": FDUK_LEAGUES.get(lg, lg), "n": int(n), "prom": round(s / n, 2), "liga_prom": round(mu, 2), "factor": round((s + k * mu) / ((n + k) * mu), 3)})
    out.sort(key=lambda x: (x["liga"], -x["factor"]))
    analisis["arbitros"] = out
    print(f" 🟨 Árbitros: {len(out)} en {len({x['liga'] for x in out})} ligas")
    return analisis

print("✅ Árbitros listo")
