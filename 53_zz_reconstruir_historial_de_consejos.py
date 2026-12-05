# ══════════════════════════════════════════════════════════════════════════
# CELDA 66b — RECONSTRUIR EL HISTORIAL DE CONSEJOS (partidos ya jugados de las últimas semanas)
# ══════════════════════════════════════════════════════════════════════════
# El registro en vivo solo guarda partidos que aún no se juegan, así que al empezar el Excel no tiene "jugados". Esto los reconstruye:
# para cada partido jugado en los últimos `dias`, corre el sistema SOLO con los datos anteriores al inicio de su bloque (sin ver el resultado),
# guarda los consejos con origen "Reconstruido" y los liquida con el resultado real. Es honesto (sin trampa de futuro), pero un poco menos fino que el
# consejo del día: usa datos de hasta `bloque` días antes y las cuotas de cierre del histórico. Se hace una sola vez por partido (ya hecho = no se repite).
RECON_CFG = {"activo": True, "dias": 21, "bloque": 7, "max_ids": 4000}

def _fixtures_desde_hist(h):
    out = []
    for _, r in h.iterrows():
        def pick(*cols):
            for c in cols:
                v = pd.to_numeric(r.get(c), errors="coerce")
                if pd.notna(v) and v > 1:
                    return float(v)
            return None
        best = {"1": pick("MaxH", "AvgH", "B365H"), "X": pick("MaxD", "AvgD", "B365D"), "2": pick("MaxA", "AvgA", "B365A"), "over_2.5": pick("Max>2.5", "Avg>2.5", "B365>2.5"), "under_2.5": pick("Max<2.5", "Avg<2.5", "B365<2.5")}
        avg = {"1": pick("AvgH", "B365H"), "X": pick("AvgD", "B365D"), "2": pick("AvgA", "B365A"), "over_2.5": pick("Avg>2.5", "B365>2.5"), "under_2.5": pick("Avg<2.5", "B365<2.5")}
        lc = r["league_code"]
        out.append({"match_id": f"{lc}_{r['date'].strftime('%Y%m%d')}_{r['home']}_{r['away']}", "date": r["date"].strftime("%Y-%m-%d"), "time": "", "home": r["home"], "away": r["away"],
                    "league_code": lc, "league": FDUK_LEAGUES.get(lc, lc), "odds_best": {k: v for k, v in best.items() if v}, "odds_avg": {k: v for k, v in avg.items() if v}})
    return out

def reconstruir_consejos(hist: pd.DataFrame, dias=None, bloque=None, hist_liq=None):
    """Devuelve cuántos consejos nuevos reconstruyó. Seguro de repetir: no duplica ni recalcula lo ya hecho."""
    dias = dias or RECON_CFG["dias"]; bloque = bloque or RECON_CFG["bloque"]
    tz = hist["date"].dt.tz; hoy = pd.Timestamp.now(tz="UTC").normalize()
    hoy = hoy if tz is not None else hoy.tz_localize(None)
    db = _cargar(); db.setdefault("consejos", []); hecho = set(db.get("recon_hecho", [])) | {c["match_id"] for c in db["consejos"]}
    ini = hoy - pd.Timedelta(days=dias)
    jug = hist[(hist["date"] >= ini) & (hist["date"] < hoy)].copy()
    if jug.empty:
        print(" ↩ Reconstrucción: no hay partidos jugados en el período"); return 0
    fx_all = [f for f in _fixtures_desde_hist(jug) if f["match_id"] not in hecho]
    if not fx_all:
        print(" ↩ Reconstrucción: todo el período ya estaba hecho"); return 0
    total = 0; fechas = sorted({f["date"] for f in fx_all}); i = 0
    while i < len(fechas):
        d0 = pd.Timestamp(fechas[i]); d1 = d0 + pd.Timedelta(days=bloque - 1)
        d0t = d0.tz_localize(tz) if tz is not None else d0
        fxb = [f for f in fx_all if d0.strftime("%Y-%m-%d") <= f["date"] <= d1.strftime("%Y-%m-%d")]
        hb = hist[hist["date"] < d0t]
        try:
            an = run_analysis_v4(history=hb, fixtures=fxb)
            for nombre, fn in (("perfil", agregar_perfil_y_consejos), ("tendencias", agregar_tendencias), ("duelo", agregar_duelo), ("calibración", calibrar_consejos)):
                try:
                    r = fn(an, hb)
                    if r is not None: an = r
                except Exception as e:
                    print(f"   ⚠ reconstrucción ({nombre}): {type(e).__name__}: {str(e)[:100]}")
            total += registrar_consejos(an, desde="1900-01-01", origen="Reconstruido")
        except Exception as e:
            print(f"   ⚠ reconstrucción {d0.date()}: {type(e).__name__}: {str(e)[:120]}")
        db = _cargar(); db["recon_hecho"] = (list(db.get("recon_hecho", [])) + [f["match_id"] for f in fxb])[-RECON_CFG["max_ids"]:]; _guardar(db)
        while i < len(fechas) and pd.Timestamp(fechas[i]) <= d1: i += 1
    try:
        liquidar_consejos(hist if hist_liq is None else hist_liq)
    except Exception as e:
        print(f"   ⚠ liquidación tras reconstruir: {e}")
    print(f" 🔁 Historial reconstruido: {total} consejos de partidos ya jugados (últimos {dias} días)")
    return total

print("✅ Reconstrucción de historial lista")
