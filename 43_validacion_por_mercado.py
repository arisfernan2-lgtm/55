# ══════════════════════════════════════════════════════════════════════════
# CELDA 55 — VALIDACIÓN POR MERCADO (¿en qué mercados sirve el modelo?)
# Walk-forward sin fuga temporal. Compara el modelo puro con (a) la frecuencia histórica y
# (b) el mercado sin margen, cuando hay cuotas históricas (1X2 y Over/Under 2.5).
# Guarda un caché de 14 días junto a tus boletos; el panel lo muestra y marca cada mercado.
# ══════════════════════════════════════════════════════════════════════════
VALID_CFG = {"dias": 730, "cache_dias": 14, "umbral_z": 1.64, "ece_max": 0.03}

def _valid_ruta():
    return os.path.join(os.path.dirname(BOLETOS_CFG["ruta"]), "validacion_mercados.json")

def _ece(p, y, bins=10):
    p = np.asarray(p, float); y = np.asarray(y, float)
    idx = np.minimum((p * bins).astype(int), bins - 1); e = 0.0; tab = []
    for b in range(bins):
        m = idx == b
        if m.sum() >= 20:
            e += m.mean() * abs(p[m].mean() - y[m].mean())
            tab.append([round(float(p[m].mean()), 3), round(float(y[m].mean()), 3), int(m.sum())])
    return float(e), tab

def _dif_z(l_mod, l_ref):
    d = np.asarray(l_mod) - np.asarray(l_ref); n = len(d)
    se = d.std(ddof=1) / np.sqrt(n) if n > 1 else np.nan
    return float(d.mean()), float(d.mean() / se) if se and se > 0 else 0.0

def validar_mercados(hist, refrescar=False):
    ruta = _valid_ruta()
    if not refrescar and os.path.exists(ruta):
        try:
            v = json.load(open(ruta, encoding="utf-8"))
            if (datetime.now() - datetime.fromisoformat(v["generado"])).days < VALID_CFG["cache_dias"]:
                print(f" ✅ Validación por mercado (caché del {v['generado'][:10]}, {v['n']:,} partidos)")
                return v
        except Exception:
            pass
    tmax = hist["date"].max(); ts = tmax - pd.Timedelta(days=VALID_CFG["dias"]); te = tmax + pd.Timedelta(days=1)
    pred = wf_predict_v4(hist, ts, te)
    if pred.empty:
        return None
    d = hist.loc[pred.index]; ok = pred["neff"] >= 8; pred, d = pred[ok], d[ok]
    P, _ = build_probs_v4(pred, d, use_market=False)
    y = _outcome_arrays(d); n = len(d); eps = 1e-9
    tr = _outcome_arrays(hist[hist["date"] < ts])
    f3 = devig_odds(odds_matrix(d, ["AvgH", "AvgD", "AvgA"])); f2 = devig_odds(odds_matrix(d, ["Avg>2.5", "Avg<2.5"]))
    has3 = ~np.isnan(f3).any(1); has2 = ~np.isnan(f2).any(1)
    out = {}
    def veredicto(nombre, l_mod, l_base, l_mkt, ece):
        db, zb = _dif_z(l_mod, l_base); r = {"n": int(len(l_mod)), "logloss_modelo": round(float(np.mean(l_mod)), 4),
            "logloss_frecuencia": round(float(np.mean(l_base)), 4), "dif_vs_frecuencia": round(db, 4), "z_vs_frecuencia": round(zb, 1), "ece": round(ece, 3)}
        if l_mkt is not None:
            dm, zm = _dif_z(l_mod, l_mkt)
            r.update({"logloss_mercado": round(float(np.mean(l_mkt)), 4), "dif_vs_mercado": round(dm, 4), "z_vs_mercado": round(zm, 1)})
            if dm < 0 and zm < -VALID_CFG["umbral_z"] and ece <= VALID_CFG["ece_max"]:
                r["veredicto"], r["motivo"] = "APTO", "Supera al mercado de forma significativa y está bien calibrado."
            elif dm > 0 and zm > VALID_CFG["umbral_z"]:
                r["veredicto"], r["motivo"] = "INFORMATIVO", "El mercado predice mejor que el modelo: no apuestes contra el mercado aquí."
            else:
                r["veredicto"], r["motivo"] = "EN OBSERVACIÓN", "Empata con el mercado: no hay ventaja demostrada."
        else:
            r["logloss_mercado"] = r["dif_vs_mercado"] = r["z_vs_mercado"] = None
            if db < 0 and zb < -2 and ece <= VALID_CFG["ece_max"]:
                r["veredicto"], r["motivo"] = "EN OBSERVACIÓN", "Mejora a la frecuencia histórica, pero no hay cuotas históricas para compararlo con el mercado."
            else:
                r["veredicto"], r["motivo"] = "NO USAR", "No mejora a la frecuencia histórica o está mal calibrado."
        return r
    # 1X2
    p3 = np.stack([P["L"], P["X"], P["V"]], 1)[has3]; r3 = y["res"][has3]; k = np.arange(len(r3))
    lm = -np.log(np.clip(p3[k, r3], eps, 1)); fr = np.array([(tr["res"] == j).mean() for j in range(3)])
    lb = -np.log(fr[r3]); lk = -np.log(np.clip(f3[has3][k, r3], eps, 1))
    oh = np.zeros_like(p3); oh[k, r3] = 1; ece, tab = _ece(p3.ravel(), oh.ravel())
    out["1x2"] = dict(nombre="Resultado 1X2", **veredicto("1x2", lm, lb, lk, ece), calibracion=tab)
    for key, col, thr, mk in (("ou25", "O25", 2.5, True), ("ou15", "O15", 1.5, False), ("ou35", "O35", 3.5, False), ("btts", "BTTS", None, False)):
        yy = (y["btts"] == 1) if thr is None else (y["tg"] > thr); base = (tr["btts"] == 1).mean() if thr is None else (tr["tg"] > thr).mean()
        sel = has2 if mk else np.ones(n, bool)
        p = np.clip(P[col][sel], eps, 1 - eps); yv = yy[sel].astype(float)
        ll = lambda q: -(yv * np.log(q) + (1 - yv) * np.log(1 - q))
        lmk = ll(np.clip(f2[sel, 0], eps, 1 - eps)) if mk else None
        ece, tab = _ece(p, yv)
        nombre = {"ou25": "Over/Under 2.5 goles", "ou15": "Over/Under 1.5 goles", "ou35": "Over/Under 3.5 goles", "btts": "Ambos marcan"}[key]
        out[key] = dict(nombre=nombre, **veredicto(key, ll(p), ll(np.full(len(p), base)), lmk, ece), calibracion=tab)
    res = {"generado": datetime.now().isoformat(timespec="seconds"), "n": int(n), "periodo": f"{ts.date()} → {tmax.date()}",
           "mercados": out, "nota": "AH, primer tiempo, corners y tarjetas no están en esta tabla: trátalos como informativos."}
    try:
        os.makedirs(os.path.dirname(ruta), exist_ok=True); json.dump(res, open(ruta, "w", encoding="utf-8"), ensure_ascii=False)
    except Exception as e:
        print(" ⚠ no pude guardar el caché de validación:", e)
    return res

def agregar_validacion(analisis, hist, refrescar=False):
    v = validar_mercados(hist, refrescar)
    analisis["validacion"] = v
    if v:
        print(f"\n VALIDACIÓN POR MERCADO ({v['n']:,} partidos, {v['periodo']}):")
        for k, m in v["mercados"].items():
            print(f"  {m['nombre']:<22} {m['veredicto']:<15} dif vs mercado: {m['dif_vs_mercado']}  vs frecuencia: {m['dif_vs_frecuencia']}  ECE {m['ece']}")
    return analisis
