# ═══════════════════════════════════════════════════════════
# CELDA 52 — CLV: ¿LA CUOTA QUE TE DIO EL SISTEMA ERA MEJOR QUE LA DE CIERRE?
# ═══════════════════════════════════════════════════════════
# Dos métricas distintas: CLV de precio (clv_precio_pct) = cuota tomada ÷ cuota de cierre − 1; EV contra cierre (clv_pct, nombre heredado) = cuota tomada × prob. de cierre sin margen − 1.
# (Antes: CLV = cuota que tomaste ÷ cuota justa de cierre − 1.) Si en promedio es positivo, estás comprando más barato que el mercado
# final (el mercado más informado). Es la mejor señal de ventaja real y se ve con ~100-200 apuestas, antes que con las ganancias.
# Flujo: (1) registrar_clv(analisis) al correr la celda 29 · (2) liquidar_clv(hist) cuando terminen los partidos.
# Usa el mismo archivo de Drive que los boletos y los consejos.
_CLV_COLS = {"1X2 Local": ["AvgCH", "AvgCD", "AvgCA", 0], "1X2 Empate": ["AvgCH", "AvgCD", "AvgCA", 1], "1X2 Visitante": ["AvgCH", "AvgCD", "AvgCA", 2],
             "Over 2.5": ["AvgC>2.5", "AvgC<2.5", None, 0], "Under 2.5": ["AvgC>2.5", "AvgC<2.5", None, 1]}
_CLV_SPEC = {"1X2 Local": {"tipo": "resultado", "res": "1"}, "1X2 Empate": {"tipo": "resultado", "res": "X"}, "1X2 Visitante": {"tipo": "resultado", "res": "2"},
             "Over 2.5": {"tipo": "total", "stat": "goles", "ambito": "total", "op": "over", "linea": 2.5},
             "Under 2.5": {"tipo": "total", "stat": "goles", "ambito": "total", "op": "under", "linea": 2.5}}

def registrar_clv(analisis: dict):
    """Guarda, para cada selección con ventaja de precio de partidos futuros, la cuota que mostró el sistema, la probabilidad justa y el filtro."""
    db = _cargar(); db.setdefault("clv", [])
    ya = {(c["match_id"], c["mercado"]) for c in db["clv"]}
    hoy = (pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=1)).strftime("%Y-%m-%d"); n = 0
    for mm in analisis.get("matches", []):
        if mm["fecha"] < hoy:
            continue
        for b in mm.get("apuestas", []):
            if not b.get("valor") or b["mercado"] not in _CLV_COLS or (mm["id"], b["mercado"]) in ya:
                continue
            db["clv"].append({"creado": datetime.now().strftime("%Y-%m-%d %H:%M"), "match_id": mm["id"], "fecha": mm["fecha"], "partido": mm["partido"],
                              "local": mm["local"], "visitante": mm["visitante"], "liga": mm["liga"], "mercado": b["mercado"],
                              "cuota": b["cuota"], "cuota_prom": b.get("cuota_prom"), "prob_justa": b.get("prob_justa"), "prob_modelo": b.get("prob_modelo_puro"),
                              "decision": b.get("decision"), "cierre": None, "clv_pct": None, "resultado": None})
            ya.add((mm["id"], b["mercado"])); n += 1
    _guardar(db)
    print(f" 📌 {n} selecciones nuevas registradas para medir CLV (total: {len(db['clv'])})")
    return n

def _cierre_fila(r, mercado):
    c1, c2, c3, k = _CLV_COLS[mercado]
    cols = [c1, c2] + ([c3] if c3 else [])
    if any(c not in r or pd.isna(r[c]) or r[c] <= 1 for c in cols):
        return None
    o = np.array([[float(r[c]) for c in cols]])
    pj = float(devig_odds(o)[0, k]); oc = float(r[cols[k]])
    return {"cuota_cierre": round(oc, 3), "prob_cierre": round(pj, 4)}

def liquidar_clv(hist: pd.DataFrame):
    """Cuando el partido ya está en el histórico con cuotas de cierre: calcula el CLV y marca si la selección se cumplió."""
    db = _cargar(); db.setdefault("clv", []); n = 0
    for c in db["clv"]:
        if c["cierre"] is not None:
            continue
        r = _fila(hist, None, c)
        if r is None:
            continue
        cl = _cierre_fila(r, c["mercado"])
        if cl is None:
            continue
        c["cierre"] = cl
        # Convención de precio: cuota tomada frente a cuota de cierre.
        c["clv_precio_pct"] = round((c["cuota"] / cl["cuota_cierre"] - 1) * 100, 2)
        c["clv_ev_cierre_pct"] = round((c["cuota"] * cl["prob_cierre"] - 1) * 100, 2)
        # Compatibilidad con el dashboard/registro histórico: clv_pct conserva el EV proxy.
        c["clv_pct"] = c["clv_ev_cierre_pct"]
        c["clv_prom_pct"] = None if not c.get("cuota_prom") else round((c["cuota_prom"] * cl["prob_cierre"] - 1) * 100, 2)
        res, _ = evaluar_linea(_CLV_SPEC[c["mercado"]], r); c["resultado"] = res; n += 1
    _guardar(db)
    print(f" 🔄 {n} selecciones con cuota de cierre medidas")
    return n

def resumen_clv(ultimos=40, imprimir=True):
    db = _cargar(); L = db.get("clv", []); cer = [c for c in L if c.get("clv_pct") is not None]
    out = {"total": len(L), "cerrados": len(cer), "pendientes": len(L) - len(cer), "por_decision": [], "ultimos": []}
    def agg(g):
        v = np.array([c["clv_pct"] for c in g], float); n = len(v)
        se = float(v.std(ddof=1) / np.sqrt(n)) if n > 1 else None
        dec = [c for c in g if c["resultado"] in (0, 1)]
        roi = float(np.mean([(c["cuota"] - 1) if c["resultado"] == 1 else -1 for c in dec]) * 100) if dec else None
        return {"n": n, "clv_medio": round(float(v.mean()), 2), "se": None if se is None else round(se, 2),
                "t": None if not se else round(float(v.mean() / se), 2),
                "clv_precio": (lambda pv: round(float(np.mean(pv)), 2) if pv else None)([c["clv_precio_pct"] for c in g if c.get("clv_precio_pct") is not None]), "pct_mejor": round(float((v > 0).mean()), 3),
                "roi_pct": None if roi is None else round(roi, 1)}
    if cer:
        out.update(agg(cer))
        for k in ("APOSTAR", "OBSERVAR", "DESCARTAR"):
            g = [c for c in cer if c.get("decision") == k]
            if g:
                out["por_decision"].append({"grupo": k, **agg(g)})
    for c in L[-ultimos:][::-1]:
        out["ultimos"].append({k: c.get(k) for k in ("fecha", "partido", "mercado", "cuota", "decision", "clv_pct", "resultado")} |
                              {"cuota_cierre": (c.get("cierre") or {}).get("cuota_cierre")})
    if imprimir:
        if not cer:
            print(f"Aún no hay selecciones medidas ({len(L)} registradas, esperando la cuota de cierre).")
        else:
            print(f"CLV medio {out['clv_medio']:+.2f}% (±{out['se']}) en {out['n']} selecciones · mejor que el cierre en {out['pct_mejor']*100:.0f}% · ROI {out['roi_pct']}%")
            for g in out["por_decision"]:
                print(f"   {g['grupo']:<9} n={g['n']:<4} CLV {g['clv_medio']:+.2f}% · mejor que cierre {g['pct_mejor']*100:.0f}%")
            if out["n"] < 100:
                print(f"   ⚠️ Con {out['n']} selecciones el CLV aún es ruido. Se vuelve informativo con 100-200.")
    return out

print("✅ CLV listo")
