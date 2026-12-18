# ════════════════════════════════════════════════════════
# AUDITORÍA DE DATOS — busca errores del propio sistema y deja data/auditoria.json (lo lee el panel de GitHub, tú y tu agente)
# ════════════════════════════════════════════════════════
AUDIT_CFG = {"tol_dias": 3, "pendiente_dias": 2, "min_cerrados": 20, "salto_acierto": 0.15, "min_ventana": 10, "cuota_min": 1.01, "cuota_max": 50.0, "salto_cuota": 0.30, "max_ejemplos": 8, "atipica_vs_media": 0.20}

def _alerta(tipo, gravedad, detalle, ids=None, n=None):
    return {"tipo": tipo, "gravedad": gravedad, "detalle": detalle, "n": n if n is not None else len(ids or []), "ejemplos": (ids or [])[:AUDIT_CFG["max_ejemplos"]]}

def auditar(hist=None, ruta=None):
    import json as _j, os as _o
    ruta = ruta or BOLETOS_CFG["ruta"]; carpeta = _o.path.dirname(ruta) or "."
    db = _j.load(open(ruta, encoding="utf-8")) if _o.path.exists(ruta) else {}
    cs = db.get("consejos", []); hoy = pd.Timestamp.now().normalize(); A = []; tol = AUDIT_CFG["tol_dias"]
    # 1) mismo partido con fechas distintas
    g = {}
    for c in cs:
        g.setdefault((c["liga"], c["partido"]), {}).setdefault(c["match_id"], c["fecha"])
    dup = [f"{k[1]} ({k[0]}): {', '.join(sorted(v.values()))}" for k, v in g.items() if len(v) > 1 and
           (max(pd.Timestamp(x) for x in v.values()) - min(pd.Timestamp(x) for x in v.values())).days <= tol]
    if dup: A.append(_alerta("partido_con_fechas_distintas", "alta", "El mismo partido está guardado con fechas diferentes (calendarios que no coinciden).", dup))
    # 2) y 3) pendientes vencidos
    jug = {}
    if hist is not None and len(hist):
        for (c, h, a), s in hist.groupby(["league_code", "home", "away"])["date"]:
            jug[(c, h, a)] = [pd.Timestamp(x).tz_localize(None) if getattr(x, "tzinfo", None) else pd.Timestamp(x) for x in s]
    v1, v2 = {}, {}
    for c in cs:
        if c.get("resultado") is None and pd.Timestamp(c["fecha"]) < hoy - pd.Timedelta(days=AUDIT_CFG["pendiente_dias"]):
            p = c["match_id"].split("_", 3); k = (p[0], p[2], p[3]) if len(p) == 4 else None
            (v1 if k and any(abs((pd.Timestamp(c["fecha"]) - d).days) <= tol for d in jug.get(k, [])) else v2).setdefault(c["match_id"], c["fecha"])
    if v1: A.append(_alerta("jugado_sin_liquidar", "alta", "El partido ya está en el histórico pero sus consejos siguen pendientes (falta el dato del mercado, p. ej. corners/tarjetas).", [f"{m} ({f})" for m, f in v1.items()]))
    if v2: A.append(_alerta("pendiente_sin_resultado", "media", "Consejos pendientes con fecha pasada y el partido no aparece en el histórico (¿aplazado o fecha equivocada?).", [f"{m} ({f})" for m, f in v2.items()]))
    # 4) grupos con pocos cerrados y acierto extremo (parece tendencia, probablemente es ruido)
    gg = {}
    for c in cs:
        if c.get("resultado") in (0, 1):
            gg.setdefault((c["liga"], c["familia"]), []).append(c["resultado"])
    rui = [f"{k[0]} · {k[1]}: {int(sum(v))}/{len(v)}" for k, v in gg.items() if 5 <= len(v) < AUDIT_CFG["min_cerrados"] and (sum(v) / len(v) >= .8 or sum(v) / len(v) <= .3)]
    if rui: A.append(_alerta("muestra_pequena", "baja", f"Grupos con menos de {AUDIT_CFG['min_cerrados']} cerrados y acierto extremo: no son conclusiones.", rui))
    # 5) cambio brusco de acierto por liga (última semana vs la anterior)
    def ac(liga, d0, d1):
        v = [c["resultado"] for c in cs if c["liga"] == liga and c.get("resultado") in (0, 1) and d0 <= pd.Timestamp(c["fecha"]) < d1]
        return (sum(v) / len(v), len(v)) if v else (None, 0)
    cam = []
    for liga in sorted({c["liga"] for c in cs}):
        a, na = ac(liga, hoy - pd.Timedelta(days=7), hoy + pd.Timedelta(days=1)); b, nb = ac(liga, hoy - pd.Timedelta(days=14), hoy - pd.Timedelta(days=7))
        if na >= AUDIT_CFG["min_ventana"] and nb >= AUDIT_CFG["min_ventana"] and abs(a - b) > AUDIT_CFG["salto_acierto"]:
            cam.append(f"{liga}: {b*100:.0f}% → {a*100:.0f}% ({nb} vs {na} cerrados)")
    if cam: A.append(_alerta("cambio_brusco_de_acierto", "media", "El acierto de la liga cambió mucho de una semana a otra (puede ser azar con pocos partidos, o un dato malo).", cam))
    # 6) cuotas fuera de rango o con saltos
    po = _o.path.join(carpeta, "odds_hist.json"); raras = []; odds = {}
    if _o.path.exists(po):
        odds = _j.load(open(po, encoding="utf-8"))
        for k, v in odds.items():
            prev = None
            for s in v.get("snaps", []):
                vals = [x for x in (s.get("a") or []) + (s.get("ou") or []) if x]
                if any(x < AUDIT_CFG["cuota_min"] or x > AUDIT_CFG["cuota_max"] for x in vals):
                    raras.append(f"{k}: cuota fuera de rango {min(vals)}–{max(vals)}"); break
                if prev and len(prev) == len(vals) and any(abs(x / y - 1) > AUDIT_CFG["salto_cuota"] for x, y in zip(vals, prev)):
                    raras.append(f"{k}: salto de más de {int(AUDIT_CFG['salto_cuota']*100)}% entre dos lecturas"); break
                prev = vals
    atip = []
    for k, v in (odds or {}).items():   # mejor cuota muy por encima de la cuota media del mercado: error de la fuente o cuota que no se podrá tomar
        sn = (v.get("snaps") or [])[-1:] or [{}]; a, m = sn[0].get("a"), sn[0].get("m")
        if a and m and len(a) == len(m):
            z = max((y / x - 1 for x, y in zip(a, m) if x and y), default=0)
            if z > AUDIT_CFG["atipica_vs_media"]:
                atip.append(f"{k}: mejor cuota {z*100:.0f}% sobre la media")
    if atip: A.append(_alerta("cuota_atipica_vs_consenso", "media", f"La mejor cuota supera en más de {int(AUDIT_CFG['atipica_vs_media']*100)}% a la media de las casas (en tus datos eso pasa en ~1-2% de las selecciones). No apuestes a esa cuota sin verificarla en tu casa.", atip))
    if raras: A.append(_alerta("cuotas_raras", "media", "Cuotas guardadas fuera de rango o con saltos grandes entre lecturas. Pueden ser errores de la fuente (o movimientos reales por noticias).", raras))
    orden = {"alta": 0, "media": 1, "baja": 2}; A.sort(key=lambda a: orden[a["gravedad"]])
    out = {"generado": datetime.now().strftime("%Y-%m-%d %H:%M"), "n_consejos": len(cs), "n_alertas": len(A), "estado": "todo normal" if not A else f"{len(A)} tipos de alerta", "alertas": A}
    with open(_o.path.join(carpeta, "auditoria.json"), "w", encoding="utf-8") as f:
        _j.dump(out, f, ensure_ascii=False, indent=1)
    print(" 🔎 Auditoría: " + out["estado"] + "".join(f"\n    · [{a['gravedad']}] {a['tipo']} ({a['n']})" for a in A))
    return out

print("✅ Auditoría de datos lista")
