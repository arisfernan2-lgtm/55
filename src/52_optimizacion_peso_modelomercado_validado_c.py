# ══════════════════════════════════════════════════════════════════════════
# CELDA 64 — OPTIMIZACIÓN: PESO MODELO–MERCADO VALIDADO + CALIBRACIÓN AUTOMÁTICA DE CONSEJOS
# ══════════════════════════════════════════════════════════════════════════
# 1) Peso modelo–mercado: hasta ahora V4["pool_a"] estaba fijo en 0 (= usar solo las cuotas sin margen). Ahora se mide fuera de muestra
#    (walk-forward) cuánto aporta el modelo: si mezclarlo mejora el log loss con significancia (z≥1.64 pareado) se usa ese peso; si no, se queda en 0.
#    Se estima por separado para 1X2 y para Más/Menos 2.5. Resultado en caché 7 días (peso_mercado.json, junto a tus boletos).
# 2) Calibración de consejos: con tus consejos ya liquidados se ajusta la probabilidad de cada familia (regresión logística ridge hacia "sin cambio").
#    Solo se aplica si, validada con validación cruzada, mejora de forma significativa; si no hay evidencia, no se toca nada.
PM_CFG = {"dias": 700, "cache_dias": 7, "grid": [0.0, 0.05, 0.1, 0.15, 0.2, 0.3, 0.4, 0.5, 0.6, 1.0], "z_min": 1.64, "n_min": 400}
CAL_CFG = {"n_min_grupo": 40, "n_min_global": 60, "lam": 15.0, "z_min": 1.28, "folds": 5}
PESO_MERCADO = {"a_1x2": float(V4.get("pool_a", 0.0)), "a_ou": float(V4.get("pool_a", 0.0)), "activo": False}

# wf_predict_v4 es lento: se memoriza para que el Motor 55 y esta celda compartan la misma corrida.
_WF_MEMO = {}
if "_wf_orig" not in globals():
    _wf_orig = wf_predict_v4
def wf_predict_v4(hist, start, end, *a, **k):
    key = (pd.Timestamp(start).value, pd.Timestamp(end).value, a, tuple(sorted(k.items())), len(hist), pd.Timestamp(hist["date"].max()).value, float(hist["goals_h"].sum()))
    if key not in _WF_MEMO:
        _WF_MEMO[key] = _wf_orig(hist, start, end, *a, **k)
    r = _WF_MEMO[key]
    return r.copy() if r is not None else r

def blend_market_probs(P, P_model, f3, f2, a=None):
    """Igual que antes (mezcla log-lineal modelo/mercado) pero con peso propio para 1X2 y para Más/Menos 2.5 (a=None → pesos validados)."""
    a1 = V4.get("pool_a_1x2", V4["pool_a"]) if a is None else a
    a2 = V4["pool_a"] if a is None else a
    P = {k: np.array(v, float) for k, v in P.items()}
    def pool(keys, fair, aa):
        ok = ~np.isnan(fair).any(axis=1)
        if not ok.any():
            return
        pm = np.clip(np.stack([P_model[k] for k in keys], 1), 1e-9, 1)
        pk = np.clip(np.where(ok[:, None], fair, pm), 1e-9, 1)
        x = pm ** aa * pk ** (1 - aa); x /= x.sum(axis=1, keepdims=True)
        for i, k in enumerate(keys):
            P[k] = np.where(ok, x[:, i], P[k])
    pool(["L", "X", "V"], f3, a1); pool(["O25", "U25"], f2, a2)
    P["1X"] = P["L"] + P["X"]; P["X2"] = P["X"] + P["V"]; P["12"] = P["L"] + P["V"]
    P["DNB_L"] = P["L"] / np.clip(P["L"] + P["V"], 1e-9, None); P["DNB_V"] = P["V"] / np.clip(P["L"] + P["V"], 1e-9, None)
    return P

def _pm_ruta():
    return os.path.join(os.path.dirname(BOLETOS_CFG["ruta"]), "peso_mercado.json")

def _pm_aplicar(r):
    V4["pool_a_1x2"] = float(r.get("a_1x2", 0.0)); V4["pool_a"] = float(r.get("a_ou", 0.0))
    PESO_MERCADO.update({"a_1x2": V4["pool_a_1x2"], "a_ou": V4["pool_a"], "activo": bool(r.get("activo"))})

def ajustar_peso_mercado(hist, refrescar=False):
    ruta = _pm_ruta()
    if not refrescar and os.path.exists(ruta):
        try:
            c = json.load(open(ruta, encoding="utf-8"))
            if (datetime.now() - datetime.fromisoformat(c["generado"])).days < PM_CFG["cache_dias"]:
                _pm_aplicar(c); print(f" ⚖️ Peso modelo–mercado (caché): 1X2 a={c['a_1x2']} · Más/Menos 2.5 a={c['a_ou']}"); return c
        except Exception:
            pass
    h = hist.copy().reset_index(drop=True); h["date"] = _m55_utc(h["date"]); h = h.sort_values("date").reset_index(drop=True)
    tmax = h["date"].max(); ts = tmax - pd.Timedelta(days=PM_CFG["dias"])
    lm = wf_predict_v4(h, ts, tmax + pd.Timedelta(days=1), refit_days=M55.get("refit_dias", V4["refit_days"]))
    d = h.loc[lm.index] if lm is not None and len(lm) else None
    base = {"generado": datetime.now().isoformat(), "a_1x2": 0.0, "a_ou": 0.0, "activo": False}
    if d is None or len(d) < PM_CFG["n_min"]:
        r = {**base, "motivo": f"muestra fuera de muestra insuficiente ({0 if d is None else len(d)} partidos): se usa solo el mercado"}; _pm_aplicar(r); print(" ⚖️", r["motivo"]); return r
    o3 = odds_matrix(d, ["AvgH", "AvgD", "AvgA"]); o2 = odds_matrix(d, ["Avg>2.5", "Avg<2.5"])
    ok1 = ~np.isnan(o3).any(1); ok2 = ~np.isnan(o2).any(1); y = _outcome_arrays(d); n = len(d); eps = 1e-9
    LL1, LL2 = {}, {}
    for a in PM_CFG["grid"]:
        P, _ = build_probs_v4(lm, d, a=a)
        p3 = np.clip(np.stack([P["L"], P["X"], P["V"]], 1)[np.arange(n), y["res"]], eps, 1); LL1[a] = -np.log(p3)
        po = np.clip(P["O25"], eps, 1 - eps); yo = (y["tg"] > 2.5).astype(float); LL2[a] = -(yo * np.log(po) + (1 - yo) * np.log(1 - po))
    def elegir(LL, ok):
        m = {a: float(LL[a][ok].mean()) for a in LL}; best = min(m, key=m.get); dd = (LL[0.0] - LL[best])[ok]
        z = float(dd.mean() / (dd.std(ddof=1) / np.sqrt(len(dd)) + 1e-12)) if best > 0 else 0.0
        a_sel = best if (best > 0 and dd.mean() > 0 and z >= PM_CFG["z_min"]) else 0.0
        return a_sel, {"n": int(ok.sum()), "ll_mercado": round(m[0.0], 4), "ll_modelo": round(m[1.0], 4), "ll_mejor": round(m[best], 4), "a_mejor": best, "z": round(z, 2)}
    a1, i1 = elegir(LL1, ok1); a2, i2 = elegir(LL2, ok2)
    r = {**base, "a_1x2": a1, "a_ou": a2, "activo": bool(a1 > 0 or a2 > 0), "i_1x2": i1, "i_ou": i2,
         "motivo": ("el modelo aporta información fuera de muestra: se mezcla con el mercado" if (a1 > 0 or a2 > 0) else "el mercado ya contiene lo que sabe el modelo: se usa el mercado solo (a=0)")}
    try:
        os.makedirs(os.path.dirname(ruta), exist_ok=True); json.dump(r, open(ruta, "w", encoding="utf-8"), ensure_ascii=False)
    except Exception as e:
        print(f"  ⚠ no pude guardar peso_mercado.json: {e}")
    _pm_aplicar(r)
    print(f" ⚖️ Peso modelo–mercado: 1X2 a={a1} (mejor a={i1['a_mejor']}, z={i1['z']}; log loss mercado {i1['ll_mercado']} · modelo solo {i1['ll_modelo']}) · "
          f"Más/Menos 2.5 a={a2} (mejor a={i2['a_mejor']}, z={i2['z']}) → {r['motivo']}")
    return r

# ───────────────────────── calibración de consejos ─────────────────────────
def _lg(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4); return np.log(p / (1 - p))
def _sg(x):
    return 1 / (1 + np.exp(-x))
def _cal_fit(p, y, lam):
    x = _lg(p); y = np.asarray(y, float)
    def f(t):
        q = np.clip(_sg(t[0] + t[1] * x), 1e-6, 1 - 1e-6)
        return -np.sum(y * np.log(q) + (1 - y) * np.log(1 - q)) + lam * (t[0] ** 2 + (t[1] - 1) ** 2)
    r = minimize(f, [0.0, 1.0], method="Nelder-Mead", options={"xatol": 1e-4, "fatol": 1e-6, "maxiter": 400}); return float(r.x[0]), float(r.x[1])
def _cal_eval(p, y):
    """Validación CRONOLÓGICA (las filas deben venir ordenadas por fecha): el tramo k se predice con un ajuste hecho solo con tramos
    anteriores (nunca con datos posteriores). El primer tramo solo entrena. Devuelve (a, b, z, aplica)."""
    p = np.asarray(p, float); y = np.asarray(y, float); n = len(p); K = CAL_CFG["folds"]
    f = np.minimum((np.arange(n) * K) // max(n, 1), K - 1); q = p.copy()
    for k in range(1, K):
        tr, te = f < k, f == k
        if te.any() and tr.sum() >= 5:
            a, b = _cal_fit(p[tr], y[tr], CAL_CFG["lam"]); q[te] = _sg(a + b * _lg(p[te]))
    ev = f >= 1; ne = int(ev.sum())
    ll = lambda pp: -(y * np.log(np.clip(pp, 1e-6, 1)) + (1 - y) * np.log(np.clip(1 - pp, 1e-6, 1)))
    d = (ll(np.clip(p, 1e-6, 1 - 1e-6)) - ll(q))[ev]
    z = float(d.mean() / (d.std(ddof=1) / np.sqrt(ne) + 1e-12)) if ne > 1 else 0.0
    a, b = _cal_fit(p, y, CAL_CFG["lam"])
    return a, b, z, bool(ne > 1 and d.mean() > 0 and z >= CAL_CFG["z_min"])

def _reconstruir_destacados(analisis):
    dest = []
    for mm in analisis.get("matches", []):
        niv = [x["nivel"] for x in mm.get("consejos", [])]
        mm["veredicto"] = ("Hay escenarios consistentes" if ("Alta" in niv or "Valor" in niv) else "Solo escenarios de confianza media" if niv else "Sin escenario claro: mejor pasar")
        for x in mm.get("consejos", [])[:2]:
            if x["nivel"] in ("Alta", "Valor"):
                dest.append({**x, "partido": mm["partido"], "fecha": mm["fecha"], "hora": mm["hora"], "liga": mm["liga"], "local": mm["local"], "visitante": mm["visitante"]})
    dest.sort(key=lambda x: ({"Valor": 0, "Alta": 1}[x["nivel"]], -x["prob"])); analisis["consejos"] = dest[:40]

def calibrar_consejos(analisis, hist=None):
    db = _cargar(); C = sorted([c for c in db.get("consejos", []) if c.get("resultado") in (0, 1) and c.get("prob") is not None], key=lambda c: (c.get("fecha") or "", c.get("creado") or ""))
    res = {"n_total": len(C), "grupos": {}, "global": None, "ajustados": 0, "retirados": 0}
    if len(C) < CAL_CFG["n_min_global"]:
        res["motivo"] = f"aún hay {len(C)} consejos cerrados (hacen falta {CAL_CFG['n_min_global']}+): no se ajusta nada"; analisis["calibracion"] = res; print(" 🎯 Calibración:", res["motivo"]); return analisis
    P = np.array([c["prob"] for c in C], float); Y = np.array([c["resultado"] == 1 for c in C], float)
    ag, bg, zg, okg = _cal_eval(P, Y); res["global"] = {"n": len(C), "a": round(ag, 3), "b": round(bg, 3), "z": round(zg, 2), "aplica": okg, "acierto": round(float(Y.mean()), 3), "prob_dicha": round(float(P.mean()), 3)}
    par = {}
    for fam in sorted({c["familia"] for c in C}):
        idx = [i for i, c in enumerate(C) if c["familia"] == fam]
        if len(idx) >= CAL_CFG["n_min_grupo"]:
            a, b, z, ok = _cal_eval(P[idx], Y[idx])
            res["grupos"][fam] = {"n": len(idx), "a": round(a, 3), "b": round(b, 3), "z": round(z, 2), "aplica": ok, "acierto": round(float(Y[idx].mean()), 3), "prob_dicha": round(float(P[idx].mean()), 3)}
            if ok:
                par[fam] = (a, b, len(idx))
    for mm in analisis.get("matches", []):
        nuevos = []
        for x in mm.get("consejos", []):
            pr = par.get(x["familia"]) or ((ag, bg, len(C)) if okg and x["familia"] not in res["grupos"] else None)
            if pr is None or x.get("prob_cruda") is not None:
                nuevos.append(x); continue
            p0 = x["prob"]; p1 = float(_sg(pr[0] + pr[1] * _lg(p0)))
            x["prob_cruda"] = p0; x["prob"] = round(p1, 3); x["cuota_justa"] = round(1 / p1, 2); x["cuota_min"] = round(1 / max(0.05, p1 - CONSEJO_CFG["buffer"]), 2)
            x["por_que"] = list(x.get("por_que", [])) + [f"Ajustado con tu historial ({pr[2]} consejos cerrados de esta familia): {p0*100:.0f}% → {p1*100:.0f}%"]
            res["ajustados"] += 1
            if p1 < CONSEJO_CFG["p_min"] or 1 / p1 < CONSEJO_CFG["fair_min"]:
                res["retirados"] += 1; continue
            if x["nivel"] == "Alta" and p1 < 0.68:
                x["nivel"] = "Media"
            nuevos.append(x)
        orden = {"Valor": 0, "Alta": 1, "Media": 2}; nuevos.sort(key=lambda x: (orden[x["nivel"]], -x["prob"])); mm["consejos"] = nuevos
    _reconstruir_destacados(analisis); analisis["calibracion"] = res
    print(f" 🎯 Calibración de consejos: {len(C)} cerrados · familias ajustadas: {[f for f in par] or 'ninguna (sin evidencia de descalibración)'} · {res['ajustados']} probabilidades corregidas, {res['retirados']} consejos retirados por quedar bajo 60%")
    return analisis

print("✅ Optimización (peso modelo–mercado y calibración) lista")
