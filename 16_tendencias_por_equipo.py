# ══════════════════════════════════════════════════════════════════════════
# CELDA 16 — TENDENCIAS POR EQUIPO (lo que muestran las páginas tipo Adam Choi)
# ══════════════════════════════════════════════════════════════════════════
def _team_rows(df: pd.DataFrame, team: str, n: int = TREND_WINDOW) -> pd.DataFrame:
    d = df[(df["home"] == team) | (df["away"] == team)].tail(n)
    return d

def team_trends(df: pd.DataFrame, team: str, n: int = TREND_WINDOW) -> dict:
    """% de partidos del equipo (últimos n) con Over 1.5/2.5/3.5, BTTS, clean sheet,
    sin marcar, y promedios de corners/tarjetas a favor y en contra. Solo
    promedia corners/tarjetas con filas que sí tienen el dato."""
    d = _team_rows(df, team, n)
    if d.empty:
        return {"n": 0}
    is_home = (d["home"] == team)
    gf = np.where(is_home, d["goals_h"], d["goals_a"])
    gc = np.where(is_home, d["goals_a"], d["goals_h"])
    tot = gf + gc
    out = {
        "n": int(len(d)),
        "over15": round(float((tot > 1.5).mean() * 100), 0),
        "over25": round(float((tot > 2.5).mean() * 100), 0),
        "over35": round(float((tot > 3.5).mean() * 100), 0),
        "btts": round(float(((gf > 0) & (gc > 0)).mean() * 100), 0),
        "win": round(float((gf > gc).mean() * 100), 0),
        "draw": round(float((gf == gc).mean() * 100), 0),
        "clean_sheet": round(float((gc == 0).mean() * 100), 0),
        "failed_to_score": round(float((gf == 0).mean() * 100), 0),
        "goles_favor": round(float(gf.mean()), 2),
        "goles_contra": round(float(gc.mean()), 2),
    }
    cf = np.where(is_home, d["HC"], d["AC"]); cc = np.where(is_home, d["AC"], d["HC"])
    ok = ~(np.isnan(cf) | np.isnan(cc))
    if ok.sum() >= 4:
        out["corners_favor"] = round(float(cf[ok].mean()), 2)
        out["corners_contra"] = round(float(cc[ok].mean()), 2)
        out["corners_total"] = round(float((cf[ok] + cc[ok]).mean()), 2)
        out["corners_over95"] = round(float(((cf[ok] + cc[ok]) > 9.5).mean() * 100), 0)
    yf = np.where(is_home, d["HY"], d["AY"]) + np.where(is_home, d["HR"], d["AR"])
    yc = np.where(is_home, d["AY"], d["HY"]) + np.where(is_home, d["AR"], d["HR"])
    ok2 = ~(np.isnan(yf) | np.isnan(yc))
    if ok2.sum() >= 4:
        out["tarjetas_favor"] = round(float(yf[ok2].mean()), 2)
        out["tarjetas_total"] = round(float((yf[ok2] + yc[ok2]).mean()), 2)
    form = []
    for gfi, gci in zip(gf[-5:], gc[-5:]):
        form.append("G" if gfi > gci else ("E" if gfi == gci else "P"))
    out["forma"] = "".join(form)
    return out

def league_table_stats(df: pd.DataFrame) -> pd.DataFrame:
    """Ranking de equipos por tendencia (Over 2.5, BTTS, corners) para el dashboard."""
    rows = []
    for team in pd.concat([df["home"], df["away"]]).unique():
        t = team_trends(df, team, n=TREND_WINDOW)
        if t.get("n", 0) >= 5:
            liga = df[(df["home"] == team) | (df["away"] == team)]["league"].iloc[-1]
            rows.append({"equipo": team, "liga": liga, **t})
    return pd.DataFrame(rows)

print("✅ Tendencias por equipo listas")
