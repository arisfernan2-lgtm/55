# ══════════════════════════════════════════════════════════════════════════
# CELDA 56 — ATAJADAS DEL PORTERO (por equipo)
# Atajadas del portero ≈ tiros a puerta que recibe − goles que recibe (football-data: HST/AST y goles).
# Esperado = tiros a puerta esperados del rival (perfil) × % de atajadas del equipo, encogido hacia la media de su liga.
# Es el portero "del equipo": no distingue titular/suplente ni lesiones. Se liquida en el panel con HST/AST y goles.
# ══════════════════════════════════════════════════════════════════════════
PORTERO_CFG = {"halflife": 400.0, "k_shrink": 100.0, "liga_dias": 730, "disp_equipo": 42.0, "disp_total": 84.0,
               "lineas_eq": [1.5, 2.5, 3.5, 4.5, 5.5], "lineas_total": [3.5, 4.5, 5.5, 6.5, 7.5], "bloque_dias": 30}

def _filas_portero(h):
    """Una fila por (equipo, partido) con tiros a puerta recibidos y atajadas."""
    h = h.dropna(subset=["HST", "AST", "goals_h", "goals_a"])
    a = pd.DataFrame({"date": h["date"], "team": h["home"], "lg": h["league_code"], "faced": h["AST"], "saves": (h["AST"] - h["goals_a"]).clip(lower=0)})
    b = pd.DataFrame({"date": h["date"], "team": h["away"], "lg": h["league_code"], "faced": h["HST"], "saves": (h["HST"] - h["goals_h"]).clip(lower=0)})
    r = pd.concat([a, b]); r["saves"] = np.minimum(r["saves"], r["faced"]); return r

def _tasas_portero(filas, ref):
    """% de atajadas por equipo (con decaimiento y encogimiento a la liga) y media de liga."""
    f = filas[filas["date"] < ref].copy()
    if f.empty:
        return {}, {}
    age = (ref - f["date"]).dt.days.to_numpy(float); w = 0.5 ** (age / PORTERO_CFG["halflife"])
    f["wf"] = f["faced"] * w; f["ws"] = f["saves"] * w
    rec = f[age <= PORTERO_CFG["liga_dias"]]
    lg = (rec.groupby("lg")["saves"].sum() / rec.groupby("lg")["faced"].sum()).to_dict()
    g = f.groupby(["team", "lg"]).agg(F=("wf", "sum"), S=("ws", "sum"), n=("faced", "size")).reset_index()
    k = PORTERO_CFG["k_shrink"]; out = {}
    for r in g.itertuples():
        s0 = lg.get(r.lg, np.nan)
        if np.isnan(s0):
            continue
        out[r.team] = {"tasa": float((r.S + k * s0) / (r.F + k)), "cruda": float(r.S / r.F) if r.F > 0 else None, "liga": float(s0), "n": int(r.n)}
    return out, lg

def validar_portero(hist):
    """¿El % de atajadas del equipo predice mejor que la media de la liga? (dado los tiros a puerta recibidos)."""
    from scipy.stats import binom
    filas = _filas_portero(hist); tmax = filas["date"].max(); ts = tmax - pd.Timedelta(days=730)
    ll_m, ll_l = [], []; t = ts
    while t < tmax:
        t2 = t + pd.Timedelta(days=PORTERO_CFG["bloque_dias"]); tasas, lg = _tasas_portero(filas, t)
        blk = filas[(filas["date"] >= t) & (filas["date"] < t2) & (filas["faced"] > 0)]
        for r in blk.itertuples():
            q = tasas.get(r.team)
            if not q:
                continue
            ll_m.append(binom.logpmf(int(r.saves), int(r.faced), float(np.clip(q["tasa"], 0.01, 0.99))))
            ll_l.append(binom.logpmf(int(r.saves), int(r.faced), float(np.clip(q["liga"], 0.01, 0.99))))
        t = t2
    d = -(np.array(ll_m) - np.array(ll_l)); n = len(d)       # logloss modelo − liga (negativo = mejor el modelo)
    dm = float(d.mean()); z = dm / (d.std(ddof=1) / np.sqrt(n)) if n > 1 else 0.0
    v = {"n": int(n), "logloss_equipo": round(float(-np.mean(ll_m)), 4), "logloss_liga": round(float(-np.mean(ll_l)), 4), "dif": round(dm, 5), "z": round(float(z), 1)}
    v["veredicto"] = "EN OBSERVACIÓN" if (dm < 0 and z < -2) else "SIN SEÑAL"
    v["motivo"] = ("El % de atajadas del equipo mejora ligeramente a la media de la liga." if v["veredicto"] == "EN OBSERVACIÓN"
                   else "El % de atajadas del equipo no mejora a la media de la liga: casi todo es azar; usa solo los tiros a puerta esperados.")
    return v

def agregar_portero(analisis, history):
    from scipy.stats import nbinom
    ref = pd.Timestamp.now(tz="UTC"); inv = {v: k for k, v in FDUK_LEAGUES.items()}
    try:
        val = validar_portero(history)                       # la validación se hace solo con clubes
    except Exception as e:
        val = None; print(" ⚠ validación de porteros:", e)
    sel = globals().get("SEL_DF")
    if sel is not None and sel[["HST", "AST"]].notna().all(axis=1).any():
        history = pd.concat([history, sel[["date", "home", "away", "goals_h", "goals_a", "HST", "AST", "league_code"]]], ignore_index=True)
    filas = _filas_portero(history); tasas, lg = _tasas_portero(filas, ref)
    def pov(mu, k, L):
        return float(np.clip(1 - nbinom.cdf(np.floor(L), k, k / (k + mu)), 1e-4, 1 - 1e-4))
    analisis["portero_validacion"] = val; n_ok = 0
    for mm in analisis.get("matches", []):
        P = mm.get("perfil") or {}; s = P.get("sot")
        if not s:
            continue
        code = inv.get(mm["liga"]) or ("SEL" if str(mm["liga"]).startswith("Selecciones") else None); s0 = lg.get(code)
        tl, tv = tasas.get(mm["local"]), tasas.get(mm["visitante"])
        if s0 is None:
            continue
        usar = not (val and val["veredicto"] == "SIN SEÑAL")      # si el % del equipo no aporta, se usa la media de la liga
        rl = tl["tasa"] if (tl and usar) else s0; rv = tv["tasa"] if (tv and usar) else s0
        fl, fv = s["esperado_visit"], s["esperado_local"]         # tiros a puerta que recibe cada portero
        ml, mv = fl * rl, fv * rv; k = PORTERO_CFG["disp_equipo"]; mu = ml + mv
        P["saves"] = {"nombre": "Atajadas del portero", "custom": True, "metodo": "tiros a puerta esperados × % de atajadas " + ("del equipo (encogido a la liga)" if usar else "medio de la liga (el % del equipo no mostró señal)"),
                      "esperado_local": round(ml, 2), "esperado_visit": round(mv, 2), "esperado_total": round(mu, 2),
                      "lineas": {str(L): round(pov(mu, PORTERO_CFG["disp_total"], L), 4) for L in PORTERO_CFG["lineas_total"]},
                      "lineas_local": {str(L): round(pov(ml, k, L), 4) for L in PORTERO_CFG["lineas_eq"]},
                      "lineas_visit": {str(L): round(pov(mv, k, L), 4) for L in PORTERO_CFG["lineas_eq"]},
                      "info": {"local": {"tasa": round(rl, 3), "cruda": round(tl["cruda"], 3) if tl and tl["cruda"] is not None else None, "n": tl["n"] if tl else 0, "sot_recibidos_esp": round(fl, 2)},
                               "visita": {"tasa": round(rv, 3), "cruda": round(tv["cruda"], 3) if tv and tv["cruda"] is not None else None, "n": tv["n"] if tv else 0, "sot_recibidos_esp": round(fv, 2)},
                               "liga": round(s0, 3)},
                      "validacion": val}
        mm["perfil"] = P; n_ok += 1
    print(f" 🧤 Atajadas del portero para {n_ok} partidos" + (f" · validación: {val['veredicto']} ({val['n']:,} registros, dif {val['dif']}, z {val['z']})" if val else ""))
    return analisis

print("✅ Atajadas del portero listas")
