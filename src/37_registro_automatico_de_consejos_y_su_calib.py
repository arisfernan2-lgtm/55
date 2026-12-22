# ══════════════════════════════════════════════════════════════════════════
# CELDA 51 — REGISTRO AUTOMÁTICO DE CONSEJOS Y SU CALIBRACIÓN
# ══════════════════════════════════════════════════════════════════════════
# Cada vez que corres el análisis se guardan los consejos "Alta" y "Valor" de partidos que aún no se juegan.
# Cuando liquidas, el sistema marca cuáles se cumplieron y te dice si sus probabilidades se cumplen en la vida real.
# Usa el mismo archivo de Drive que los boletos (BOLETOS_CFG["ruta"]).

def _depurar_consejos(db, tol=3):
    """Un mismo partido (liga + local-visitante) guardado con dos fechas a ≤`tol` días es el mismo partido contado dos veces (calendarios distintos o reconstrucción).
    Se queda UNA versión: la que tiene más consejos (la 'En vivo' suele ser la completa); si empatan, la más temprana. Se borran todas las filas de la otra, cerradas o no,
    para que no cuenten doble en aciertos, ROI y calibración."""
    grupos = {}
    for i, c in enumerate(db.get("consejos", [])):
        grupos.setdefault((c["liga"], c["partido"]), {}).setdefault(c["match_id"], []).append(i)
    quitar = []
    for k, ms in grupos.items():
        if len(ms) < 2:
            continue
        fecha = {m: pd.Timestamp(db["consejos"][ix[0]]["fecha"]) for m, ix in ms.items()}
        pend = sorted(ms, key=lambda m: (-len(ms[m]), fecha[m]))
        elegidos = []
        for m in pend:
            if any(abs((fecha[m] - fecha[e]).days) <= tol for e in elegidos):
                quitar.extend(ms[m])
            else:
                elegidos.append(m)
    for i in sorted(set(quitar), reverse=True):
        del db["consejos"][i]
    return len(set(quitar))

def _purgar_fechas_viejas(db, analisis, tol=3):
    """Si el calendario de HOY trae un partido (liga + local-visitante) con una fecha, los consejos PENDIENTES del mismo partido guardados con otra fecha (a ≤tol días)
    son de un calendario viejo o equivocado: se eliminan para que la fecha actual mande (y no bloqueen a los consejos nuevos)."""
    act = {(m["liga"], m["partido"]): (pd.Timestamp(m["fecha"]), m["id"]) for m in analisis.get("matches", [])}
    quitar = [i for i, c in enumerate(db.get("consejos", []))
              if c.get("resultado") is None and (c["liga"], c["partido"]) in act
              and act[(c["liga"], c["partido"])][1] != c["match_id"] and abs((pd.Timestamp(c["fecha"]) - act[(c["liga"], c["partido"])][0]).days) <= tol]
    for i in reversed(quitar):
        del db["consejos"][i]
    return len(quitar)

def registrar_consejos(analisis: dict, niveles=("Alta", "Valor", "Media"), desde=None, origen="En vivo"):
    """Guarda los consejos del análisis actual (solo partidos de hoy en adelante, para no registrar con el resultado ya conocido)."""
    db = _cargar(); db.setdefault("consejos", [])
    nv = _purgar_fechas_viejas(db, analisis)
    if nv:
        print(f"   🧹 {nv} consejos pendientes con fecha vieja del mismo partido eliminados (manda la fecha del calendario actual)")
    nd = _depurar_consejos(db)
    if nd:
        print(f"   🧹 {nd} consejos duplicados (mismo partido con otra fecha) eliminados")
    ya = {(c["match_id"], c["mercado"]) for c in db["consejos"]}
    cerca = {}
    for c in db["consejos"]:
        cerca.setdefault((c["liga"], c["partido"]), []).append((pd.Timestamp(c["fecha"]), c["match_id"]))
    hoy = desde or (pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=1)).strftime("%Y-%m-%d"); n = 0
    for mm in analisis.get("matches", []):
        if mm["fecha"] < hoy:
            continue
        for x in mm.get("consejos", []):
            gemelo = any(abs((pd.Timestamp(mm["fecha"]) - d0).days) <= 3 and mid != mm["id"] for d0, mid in cerca.get((mm["liga"], mm["partido"]), []))
            if x["nivel"] in niveles and x.get("spec") and (mm["id"], x["mercado"]) not in ya and not gemelo:
                db["consejos"].append({"creado": datetime.now().strftime("%Y-%m-%d %H:%M"), "match_id": mm["id"], "fecha": mm["fecha"], "partido": mm["partido"],
                                       "local": mm["local"], "visitante": mm["visitante"], "liga": mm["liga"], "mercado": x["mercado"], "familia": x["familia"],
                                       "nivel": x["nivel"], "prob": x.get("prob_cruda", x["prob"]), "cuota_justa": x["cuota_justa"], "cuota_min": x["cuota_min"], "spec": x["spec"],
                                       "resultado": None, "detalle": "", "origen": origen, "fp": x.get("fp"), "vr": version_reglas()})
                ya.add((mm["id"], x["mercado"])); n += 1
    _guardar(db)
    print(f" 📝 {n} consejos nuevos registrados (total guardados: {len(db['consejos'])})")
    return n


ROI_MERCADO_CFG = {"boot": 2000, "semilla": 55, "min_n": 20}
_ROI_COLS = {"1": ("AvgCH", "AvgH", "B365H"), "X": ("AvgCD", "AvgD", "B365D"), "2": ("AvgCA", "AvgA", "B365A"),
             "over": ("AvgC>2.5", "Avg>2.5", "B365>2.5"), "under": ("AvgC<2.5", "Avg<2.5", "B365<2.5")}

def calibracion_familias(cer, tramos=(0.0, 0.65, 0.70, 0.75, 1.01), min_n=30):
    """Por familia: Brier del modelo frente a un BASE que siempre dice 'la tasa de acierto de la familia' y acierto por tramos de probabilidad.
    Si el Brier del modelo no es menor que el del base, las probabilidades no distinguen mejor unas líneas de otras (el base es EN muestra: favorece al base)."""
    out = []
    for f in sorted({c["familia"] for c in cer}):
        g = [c for c in cer if c["familia"] == f and c.get("prob") is not None]
        if len(g) < min_n:
            continue
        p = np.array([c["prob"] for c in g], float); y = np.array([c["resultado"] == 1 for c in g], float)
        br = float(((p - y) ** 2).mean()); b0 = float(((y.mean() - y) ** 2).mean()); tr = []
        for lo, hi in zip(tramos[:-1], tramos[1:]):
            m = (p >= lo) & (p < hi)
            if m.sum() >= 5:
                tr.append({"tramo": f"{lo*100:.0f}–{min(hi,1)*100:.0f}%", "n": int(m.sum()), "acierto": round(float(y[m].mean()), 3), "prob_dicha": round(float(p[m].mean()), 3)})
        out.append({"familia": f, "n": len(g), "acierto": round(float(y.mean()), 3), "prob_dicha": round(float(p.mean()), 3), "brier": round(br, 4), "brier_base": round(b0, 4),
                    "aporta": bool(br < b0 - 0.002), "tramos": tr})
    return out

def picks_historial_resuelto(db, ruta=None, max_n=80):
    """Picks que el sistema recomendó cada día (data/picks_historial.json) con su resultado, buscado en el registro por partido+fecha+mercado.
    resultado: 1 acertó, 0 falló, None pendiente (los remates/faltas/tarjetas se liquidan cuando football-data.co.uk publica el partido: 2-5 días)."""
    import os as _o, json as _j
    ruta = ruta or _o.path.join(_o.path.dirname(BOLETOS_CFG["ruta"]) or ".", "picks_historial.json")
    if not _o.path.exists(ruta):
        return {"resumen": {"n": 0, "ok": 0, "fallo": 0, "pend": 0}, "lista": []}
    idx = {(c["partido"], c["fecha"], c["mercado"]): c.get("resultado") for c in db.get("consejos", [])}
    L = []
    for h in _j.load(open(ruta, encoding="utf-8")):
        r = idx.get((h["partido"], h["fecha"], h["mercado"]))
        L.append({**h, "resultado": r if r in (0, 1) else None})
    L.sort(key=lambda h: (h["dia"], h["prob"]), reverse=True)
    ok = sum(h["resultado"] == 1 for h in L); fa = sum(h["resultado"] == 0 for h in L)
    return {"resumen": {"n": len(L), "ok": ok, "fallo": fa, "pend": len(L) - ok - fa}, "lista": L[:max_n]}

def version_reglas():
    """Hash corto de los parámetros que deciden qué se recomienda: permite medir el rendimiento antes y después de cada cambio de reglas."""
    import hashlib, json as _js
    cfg = {"V4": {k: v for k, v in (globals().get("V4") or {}).items() if isinstance(v, (int, float, str, bool))},
           "CONSEJO": {k: v for k, v in (globals().get("CONSEJO_CFG") or {}).items() if isinstance(v, (int, float, str, bool))}}
    return hashlib.sha1(_js.dumps(cfg, sort_keys=True).encode()).hexdigest()[:8]

def _mercado_con_cuota(spec):
    """Solo líneas con precio directo en football-data: 1X2 simple y Over/Under 2.5 de goles totales."""
    if spec.get("tipo") == "resultado" and spec.get("res") in ("1", "X", "2"):
        return spec["res"], {"1": "1X2 Local", "X": "1X2 Empate", "2": "1X2 Visitante"}[spec["res"]]
    if spec.get("tipo") == "total" and spec.get("stat") == "goles" and spec.get("ambito") == "total" and spec.get("linea") == 2.5 and spec.get("op") in ("over", "under"):
        return spec["op"], "Más de 2.5 goles" if spec["op"] == "over" else "Menos de 2.5 goles"
    return None, None

def _roi_resumen(profits, bloques=None):
    """ROI medio e intervalo bootstrap 95%. Con `bloques` (id de partido por fila) se remuestrean PARTIDOS completos: las líneas de un mismo
    partido no son evidencia independiente, y tratarlas así estrecharía el intervalo."""
    x = np.asarray(profits, float); n = len(x)
    rng = np.random.default_rng(ROI_MERCADO_CFG["semilla"])
    if bloques is None:
        m = rng.choice(x, (ROI_MERCADO_CFG["boot"], n)).mean(axis=1); nb = n
    else:
        g = pd.DataFrame({"b": list(bloques), "x": x}).groupby("b")["x"].agg(["sum", "count"]); S = g["sum"].to_numpy(float); N = g["count"].to_numpy(float); nb = len(g)
        idx = rng.integers(0, nb, (ROI_MERCADO_CFG["boot"], nb)); m = S[idx].sum(axis=1) / N[idx].sum(axis=1)
    return {"n": int(n), "n_partidos": int(nb), "acierto": round(float((x > 0).mean()), 4), "roi": round(float(x.mean()), 4),
            "ic_lo": round(float(np.percentile(m, 2.5)), 4), "ic_hi": round(float(np.percentile(m, 97.5)), 4),
            "p_perdida": round(float((m <= 0).mean()), 3)}

def roi_mercado(db, hist):
    """ROI REAL de los consejos cerrados que tienen precio de mercado (1X2 y O/U 2.5) con cuota de cierre promedio, stake plano de 1, y su intervalo (bootstrap 95%).
    `p_perdida` = fracción de remuestreos donde el ROI es ≤ 0: cerca de 1 = pierde; cerca de 0 = gana; cerca de 0.5 = no se puede distinguir de la suerte."""
    filas = []
    for c in db.get("consejos", []):
        if c.get("resultado") not in (0, 1):
            continue
        k, nom = _mercado_con_cuota(c.get("spec", {}))
        if k is None:
            continue
        r = _fila(hist, None, c)
        if r is None:
            continue
        cuota = next((float(r[col]) for col in _ROI_COLS[k] if col in r and r[col] is not None and not pd.isna(r[col]) and float(r[col]) > 1), None)
        if cuota is None:
            continue
        filas.append({"mid": c.get("match_id") or f"s{len(filas)}", "mercado": nom, "liga": c.get("liga", ""), "origen": c.get("origen", ""), "profit": (cuota - 1) if c["resultado"] == 1 else -1.0})
    out = {"n_total": len(filas), "tipo": "simulacion", "nota": "SIMULACIÓN, no ROI ejecutado: usa la cuota de cierre PROMEDIO de football-data, que quizá nadie pudo tomar (no hay casa, hora ni stake reales). Intervalo por partidos (no por líneas sueltas). Stake plano de 1 unidad; ganada = cuota-1, perdida = -1; las pendientes, anuladas y pushes no cuentan. Solo 1X2 y Over/Under 2.5."}
    if len(filas) < ROI_MERCADO_CFG["min_n"]:
        out["estado"] = "POCOS DATOS"; return out
    d = pd.DataFrame(filas); out["estado"] = "OK"; out["global"] = _roi_resumen(d["profit"], d["mid"])
    out["por_mercado"] = {m: _roi_resumen(g["profit"], g["mid"]) for m, g in d.groupby("mercado") if len(g) >= 8}
    out["por_liga"] = {l: _roi_resumen(g["profit"], g["mid"]) for l, g in d.groupby("liga") if len(g) >= 15}
    return out

def liquidar_consejos(hist: pd.DataFrame, usar_champions=True):
    """Marca cada consejo pendiente como cumplido / fallado / anulado cuando ya hay resultado (y estadísticas, si las necesita)."""
    db = _cargar(); db.setdefault("consejos", []); ucl = None
    if usar_champions:
        try:
            ucl = completar_ucl_con_fd(alinear_nombres_ucl(fetch_ucl_raw(), hist))
        except Exception:
            ucl = None
    n = 0
    for c in db["consejos"]:
        if c["resultado"] is not None:
            continue
        r = _fila(hist, ucl, c)
        if r is None:
            continue
        res, det = evaluar_linea(c["spec"], r); c["detalle"] = det
        if res is not None:
            c["resultado"] = res; n += 1
    try:
        db["roi_mercado"] = roi_mercado(db, hist)
    except Exception as e:
        print(f"  ⚠️ ROI de mercado no calculado: {e}")
    _guardar(db)
    print(f" 🔄 {n} consejos liquidados")
    return n

def ver_consejos(ultimos=15):
    db = _cargar(); L = db.get("consejos", [])[-ultimos:]
    for c in L:
        print(f"   {_ICON[c['resultado']]} [{c['nivel']}] {c['partido']} [{c['fecha']}] · {c['mercado']} · modelo {c['prob']*100:.0f}%" + (f" → {c['detalle']}" if c["detalle"] else ""))
    if not L:
        print("Aún no hay consejos registrados.")

def calibracion_consejos(exportar=True):
    """¿Se cumplen las probabilidades que da el sistema? Acierto real vs probabilidad dicha, por nivel y por tipo de línea, y ROI teórico."""
    db = _cargar(); C = db.get("consejos", [])
    if not C:
        print("Aún no hay consejos registrados. Ejecuta registrar_consejos(analisis)."); return None
    d = pd.DataFrame(C); cer = d[d["resultado"].isin([0, 1])].copy()
    print(f"\n📊 {len(d)} consejos registrados · {len(cer)} con resultado · {int((d['resultado'].isna()).sum())} pendientes · {int((d['resultado']==2).sum())} anulados")
    if len(cer) == 0:
        return d
    cer["ok"] = cer["resultado"] == 1
    cer["gan_justa"] = np.where(cer["ok"], cer["cuota_justa"].astype(float) - 1, -1.0)
    cer["gan_min"] = np.where(cer["ok"], cer["cuota_min"].astype(float) - 1, -1.0)
    def tabla(col):
        t = cer.groupby(col).agg(n=("ok", "size"), cumplidos=("ok", "sum"), acierto=("ok", "mean"), prob_dicha=("prob", "mean"),
                                 roi_cuota_justa=("gan_justa", "mean"), roi_cuota_min=("gan_min", "mean"))
        for k in ("acierto", "prob_dicha", "roi_cuota_justa", "roi_cuota_min"):
            t[k] = (t[k] * 100).round(1)
        return t
    print("\nPor nivel:"); print(tabla("nivel").to_string())
    print("\nPor tipo de línea:"); print(tabla("familia").to_string())
    cer["tramo"] = pd.cut(cer["prob"].astype(float), [0, .65, .75, 1.0], labels=["<65%", "65-75%", ">75%"])
    print("\nCalibración (prob. dicha vs acierto real):"); print(tabla("tramo").loc[:, ["n", "acierto", "prob_dicha"]].to_string())
    print(f"\nTotal: acierto {cer['ok'].mean()*100:.1f}% vs {cer['prob'].astype(float).mean()*100:.1f}% que decía el sistema.")
    print("ROI a cuota justa = lo que ganarías si te pagaran exactamente la cuota justa (0% = calibración perfecta). "
          "ROI a cuota mín. = si la casa pagó la cuota mínima sugerida (en 'Valor': la cuota real encontrada).")
    if len(cer) < 100:
        print("⚠️ Menos de 100 consejos cerrados: estos porcentajes aún son mayormente ruido (con 30 consejos el error típico es ±9 puntos). Sigue registrando.")
    if exportar:
        p = os.path.splitext(BOLETOS_CFG["ruta"])[0] + "_consejos.csv"
        d.drop(columns=["spec"]).to_csv(p, index=False, encoding="utf-8-sig"); print(f"💾 Detalle en {p}")
    return d

def armar_resultados(hist: pd.DataFrame, dias=30) -> list:
    """Resultados y estadísticas de los partidos de los últimos `dias` días, para que el panel liquide tus boletos por sí solo."""
    ahora = pd.Timestamp.now(tz="UTC"); d = hist[hist["date"] >= ahora.normalize() - pd.Timedelta(days=dias)]
    cols = ["HC", "AC", "HST", "AST", "HS", "AS", "HF", "AF", "HY", "AY", "HR", "AR"]; out = []
    for _, r in d.iterrows():
        row = {"fecha": r["date"].strftime("%Y-%m-%d"), "local": r["home"], "visitante": r["away"], "gh": int(r["goals_h"]), "ga": int(r["goals_a"])}
        for c in cols:
            v = r.get(c, np.nan); row[c] = None if pd.isna(v) else int(v)
        for c, k in (("HTHG", "hh"), ("HTAG", "ha")):
            v = r.get(c, np.nan); row[k] = None if pd.isna(v) else int(v)
        out.append(row)
    try:
        u = completar_ucl_con_fd(alinear_nombres_ucl(fetch_ucl_raw(), hist))
        u = u[(u["date"] >= ahora.normalize() - pd.Timedelta(days=dias))].dropna(subset=["goals_h", "goals_a"])
        for _, r in u.iterrows():
            row = {"fecha": r["date"].strftime("%Y-%m-%d"), "local": r["home"], "visitante": r["away"], "gh": int(r["goals_h"]), "ga": int(r["goals_a"])}
            row.update({c: None for c in cols}); out.append(row)
    except Exception:
        pass
    return out

def armar_registro(ultimos=60):
    """Resumen para la pestaña 'Registro' del panel: calibración de los consejos, últimos consejos y boletos."""
    db = _cargar(); C = db.get("consejos", []); B = db.get("boletos", [])
    out = {"consejos": {"total": len(C), "cerrados": 0, "pendientes": sum(c["resultado"] is None for c in C), "anulados": sum(c["resultado"] == 2 for c in C),
                        "por_nivel": [], "por_familia": [], "ultimos": []},
           "boletos": []}
    cer = [c for c in C if c["resultado"] in (0, 1)]; out["consejos"]["cerrados"] = len(cer)
    def grupos(key, base=None):
        base = cer if base is None else base; res = []
        for k in sorted({c[key] for c in base}):
            g = [c for c in base if c[key] == k]; ok = np.mean([c["resultado"] == 1 for c in g]); pr = np.mean([c["prob"] for c in g])
            rj = np.mean([(c["cuota_justa"] - 1) if c["resultado"] == 1 else -1 for c in g])
            res.append({"grupo": k, "n": len(g), "acierto": round(float(ok), 4), "prob_dicha": round(float(pr), 4), "roi_justa": round(float(rj), 4)})
        return res
    out["consejos"]["roi_mercado"] = db.get("roi_mercado")
    out["consejos"]["por_nivel"] = grupos("nivel"); out["consejos"]["por_familia"] = grupos("familia"); out["consejos"]["por_liga"] = grupos("liga")
    ext = [{**c, "_mes": str(c.get("fecha", ""))[:7] or "s/f", "_orig": {"M": "mercado sin margen", "P": "modelo propio"}.get(c.get("fp"), "sin etiqueta"), "_vr": c.get("vr") or "antes de versionar"} for c in cer]
    out["consejos"]["picks_historial"] = picks_historial_resuelto(db)
    out["consejos"]["calibracion_familias"] = calibracion_familias(cer)
    out["consejos"]["por_mes"] = grupos("_mes", ext); out["consejos"]["por_origen_prob"] = grupos("_orig", ext); out["consejos"]["por_version_reglas"] = grupos("_vr", ext)
    # lista para la sección "Consejos por liga y mercado": cerrados de las últimas 3 semanas + todos los pendientes (compacta, para que el panel no pese)
    lim = (pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=21)).strftime("%Y-%m-%d")
    lis = [c for c in C if c["resultado"] is None or c["fecha"] >= lim]
    out["consejos"]["lista"] = [[c["fecha"], c["partido"], c.get("liga", ""), c.get("familia", ""), c["mercado"], c.get("nivel", ""), round(c["prob"], 3), c.get("cuota_justa"), c.get("cuota_min"),
                                 c["resultado"], c.get("detalle", ""), c["match_id"]] for c in sorted(lis, key=lambda x: (x["fecha"], x["partido"]))][:6000]
    out["consejos"]["serie"] = [{"f": c["fecha"], "l": c.get("liga", ""), "g": c.get("familia", ""), "n": c.get("nivel", ""), "p": c["prob"], "m": c.get("match_id", ""), "r": int(c["resultado"] == 1), "o": "R" if c.get("origen") == "Reconstruido" else "V"} for c in sorted(cer, key=lambda c: (c["fecha"], c.get("creado", "")))][-12000:]
    if cer:
        out["consejos"]["acierto"] = round(float(np.mean([c["resultado"] == 1 for c in cer])), 4)
        out["consejos"]["prob_dicha"] = round(float(np.mean([c["prob"] for c in cer])), 4)
    for c in C[-ultimos:][::-1]:
        out["consejos"]["ultimos"].append({k: c[k] for k in ("fecha", "partido", "mercado", "nivel", "prob", "resultado", "detalle")})
    for b in B[::-1]:
        out["boletos"].append({"id": b["id"], "nombre": b["nombre"], "tipo": b["tipo"], "casa": b.get("casa", ""), "stake": b["stake"], "cuota_total": round(b["cuota_total"], 2),
                               "estado": b["estado"], "ganancia": b["ganancia"],
                               "lineas": [{"partido": l["partido"], "fecha": l["fecha"], "texto": l["texto"], "cuota": l["cuota"], "prob_modelo": l["prob_modelo"],
                                           "resultado": l["resultado"], "detalle": l["detalle"]} for l in b["lineas"]]})
    try:
        out["clv"] = resumen_clv(imprimir=False)
    except Exception:
        out["clv"] = None
    return out

print("✅ Registro automático de consejos listo")
