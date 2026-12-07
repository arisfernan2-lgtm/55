# ══════════════════════════════════════════════════════════════════════════
# CELDA 44 — PERFIL POR SEDE: tiros, tiros a puerta, corners y tarjetas (local/visitante, a favor y en contra, sin valores extremos)
# ══════════════════════════════════════════════════════════════════════════
PERFIL_STATS = {"sot": ("HST", "AST", "Tiros a puerta"), "shots": ("HS", "AS", "Tiros"), "corners": ("HC", "AC", "Corners"),
                "cards": ("CH", "CA", "Tarjetas"), "fouls": ("HF", "AF", "Faltas")}
PERFIL_CFG = {"k_shrink": 12.0, "n_venue": 30, "halflife": 400.0, "win_lo": 5.0, "win_hi": 95.0, "league_days": 730,
              "disp": {"sot": 84.0, "shots": 76.0, "corners": 43.0, "cards": 18.0, "fouls": 147.0}}

def _w(x, lo, hi):
    return np.clip(x, lo, hi)

class PerfilIndex:
    """
    Por equipo y sede (casa/fuera) guarda lo que HACE (a favor) y lo que PERMITE (en contra) en cada partido.
    Los valores extremos se recortan a los percentiles 5-95 de la liga para que un partido atípico no mueva el promedio,
    y la estimación es: media de liga × (a favor del equipo / media de liga) × (lo que permite el rival / media de liga),
    con contracción hacia la liga cuando hay pocos partidos y más peso a lo reciente.
    """
    def __init__(self, hist: pd.DataFrame, train_end=None):
        h = hist.copy()
        h["CH"] = h["HY"] + h["HR"]; h["CA"] = h["AY"] + h["AR"]
        self.h = h.sort_values("date").reset_index(drop=True)
        self.t = {}; self.lg = {}; self.q = {}
        te = train_end if train_end is not None else h["date"].max() + pd.Timedelta(days=1)
        for s, (ch, ca, _) in PERFIL_STATS.items():
            if ch not in h.columns:
                continue
            for lg, g in h.groupby("league_code"):
                tr = g[g["date"] < te]
                v = np.concatenate([tr[ch].dropna().to_numpy(float), tr[ca].dropna().to_numpy(float)])
                if len(v) < 200:
                    continue
                self.q[(s, lg)] = (np.percentile(v, PERFIL_CFG["win_lo"]), np.percentile(v, PERFIL_CFG["win_hi"]))
        for s, (ch, ca, _) in PERFIL_STATS.items():
            if ch not in h.columns:
                continue
            d = self.h.dropna(subset=[ch, ca])
            for lg, g in d.groupby("league_code"):
                if (s, lg) not in self.q:
                    continue
                lo, hi = self.q[(s, lg)]
                dates = g["date"].to_numpy("datetime64[ns]")
                fh, fa = _w(g[ch].to_numpy(float), lo, hi), _w(g[ca].to_numpy(float), lo, hi)
                self.lg[(s, lg)] = {"dates": dates, "ch": np.cumsum(fh), "ca": np.cumsum(fa)}
                for side, tcol, own, opp in (("H", "home", ch, ca), ("A", "away", ca, ch)):
                    for tm, gg in g.groupby(tcol):
                        self.t[(s, tm, side)] = {"dates": gg["date"].to_numpy("datetime64[ns]"), "for": _w(gg[own].to_numpy(float), lo, hi),
                                                  "against": _w(gg[opp].to_numpy(float), lo, hi), "raw_for": gg[own].to_numpy(float),
                                                  "raw_against": gg[opp].to_numpy(float), "lg": lg}

    def _lg_mean(self, s, lg, ref):
        L = self.lg.get((s, lg))
        if L is None:
            return None
        r = np.datetime64(ref.tz_convert(None) if getattr(ref, "tzinfo", None) else ref, "ns")
        j = np.searchsorted(L["dates"], r); i = np.searchsorted(L["dates"], r - np.timedelta64(PERFIL_CFG["league_days"], "D"))
        n = j - i
        if n < 60:
            return None
        return (L["ch"][j - 1] - (L["ch"][i - 1] if i > 0 else 0)) / n, (L["ca"][j - 1] - (L["ca"][i - 1] if i > 0 else 0)) / n

    def _team(self, s, team, side, ref, mu_for, mu_ag, detail=False):
        T = self.t.get((s, team, side))
        if T is None:
            return None
        r = np.datetime64(ref.tz_convert(None) if getattr(ref, "tzinfo", None) else ref, "ns")
        j = np.searchsorted(T["dates"], r); i = max(0, j - PERFIL_CFG["n_venue"])
        n = j - i
        if n == 0:
            return None
        age = (r - T["dates"][i:j]).astype("timedelta64[D]").astype(float)
        w = 0.5 ** (age / PERFIL_CFG["halflife"]); k = PERFIL_CFG["k_shrink"]
        f = (np.sum(w * T["for"][i:j]) + k * mu_for) / (np.sum(w) + k)
        a = (np.sum(w * T["against"][i:j]) + k * mu_ag) / (np.sum(w) + k)
        out = {"n": int(n), "f": float(f), "a": float(a)}
        if detail:
            rf, ra = T["raw_for"][i:j], T["raw_against"][i:j]
            out.update({"favor_media": float(rf.mean()), "favor_mediana": float(np.median(rf)), "favor_recortada": float(T["for"][i:j].mean()),
                        "contra_media": float(ra.mean()), "contra_mediana": float(np.median(ra)), "contra_recortada": float(T["against"][i:j].mean()),
                        "ult_favor": [float(x) for x in rf[-8:]], "ult_contra": [float(x) for x in ra[-8:]], "ult_total": [float(x) for x in (rf + ra)[-8:]]})
        return out

    def esperado(self, s, home, away, ref, lg=None, detail=False, cruzado=False):
        """Esperado (local, visitante) de la estadística s, o None si no hay muestra."""
        Th = self.t.get((s, home, "H"))
        if lg is None and cruzado:
            Ta = self.t.get((s, away, "A"))
            if Th is None or Ta is None:
                return None
            mH, mA = self._lg_mean(s, Th["lg"], ref), self._lg_mean(s, Ta["lg"], ref)
            if mH is None or mA is None:
                return None
            a = self._team(s, home, "H", ref, mH[0], mH[1], detail); b = self._team(s, away, "A", ref, mA[1], mA[0], detail)
            if a is None or b is None:
                return None
            mh, ma = 0.5 * (mH[0] + mA[0]), 0.5 * (mH[1] + mA[1])      # media común; cada equipo aporta su factor relativo a SU liga
            eh = mh * (a["f"] / mH[0]) * (b["a"] / mA[0]); ea = ma * (b["f"] / mA[1]) * (a["a"] / mH[1])
            return {"eh": float(eh), "ea": float(ea), "mu_h": float(mh), "mu_a": float(ma), "local_casa": a, "visita_fuera": b}
        lg = lg or (Th["lg"] if Th else None)
        if lg is None:
            Ta = self.t.get((s, away, "A")); lg = Ta["lg"] if Ta else None
        if lg is None:
            return None
        m = self._lg_mean(s, lg, ref)
        if m is None:
            return None
        mh, ma = m
        a = self._team(s, home, "H", ref, mh, ma, detail); b = self._team(s, away, "A", ref, ma, mh, detail)
        if a is None or b is None:
            return None
        eh = mh * (a["f"] / mh) * (b["a"] / mh); ea = ma * (b["f"] / ma) * (a["a"] / ma)
        return {"eh": float(eh), "ea": float(ea), "mu_h": float(mh), "mu_a": float(ma), "local_casa": a, "visita_fuera": b}

PERFIL_LINEAS = {"sot": [7.5, 8.5, 9.5, 10.5], "shots": [21.5, 23.5, 25.5, 27.5], "corners": [8.5, 9.5, 10.5, 11.5],
                 "cards": [3.5, 4.5, 5.5], "fouls": [22.5, 24.5, 26.5]}
PERFIL_LINEAS_EQ = {"sot": [3.5, 4.5, 5.5], "corners": [4.5, 5.5, 6.5], "cards": [1.5, 2.5]}

def _p_over(mu, k, line):
    return float(np.clip(1 - nbinom.cdf(np.floor(line), k, k / (k + mu)), 1e-4, 1 - 1e-4))

PERFIL_CACHE = {}

def perfil_partido(dl: pd.DataFrame, idx: "PerfilIndex", home: str, away: str, ref=None, lg=None, cruzado=False) -> dict:
    """
    Para cada estadística: esperado de cada equipo = promedio de (a) el modelo de conteo ajustado a toda la liga (como corners V4) y
    (b) el perfil por sede sin extremos. Fuera de muestra, ese promedio fue mejor que cada uno por separado.
    Devuelve esperados, probabilidades de líneas y el detalle transparente (media, mediana, recortada y últimos partidos).
    """
    ref = ref if ref is not None else pd.Timestamp.now(tz="UTC")
    d = dl.copy(); d["CH"] = d["HY"] + d["HR"]; d["CA"] = d["AY"] + d["AR"]
    out = {}
    for s, (ch, ca, nombre) in PERFIL_STATS.items():
        if ch not in d.columns:
            continue
        e = idx.esperado(s, home, away, ref, lg=lg, detail=True, cruzado=cruzado)
        if e is None:
            continue
        eh, ea = e["eh"], e["ea"]; metodo = "perfil"
        try:
            if cruzado:
                raise ValueError("equipos de ligas distintas: solo perfil por sede")
            ck = (lg, s, str(ref.date()))
            if lg is not None and ck in PERFIL_CACHE:
                mc = PERFIL_CACHE[ck]
            else:
                mc = fit_count_model(d, ref, (ch, ca), with_disp=False, min_matches=100)
                if lg is not None:
                    PERFIL_CACHE[ck] = mc
            if mc is not None:
                mh, ma, nh, na = predict_lambdas_v4(mc, [home], [away])
                if min(nh[0], na[0]) >= 8:
                    eh, ea = 0.5 * (eh + float(mh[0])), 0.5 * (ea + float(ma[0])); metodo = "perfil + modelo de liga"
        except Exception:
            pass
        k = PERFIL_CFG["disp"][s]; mu = eh + ea
        o = {"nombre": nombre, "metodo": metodo, "esperado_local": round(eh, 2), "esperado_visit": round(ea, 2), "esperado_total": round(mu, 2),
             "lineas": {str(L): round(_p_over(mu, k, L), 4) for L in PERFIL_LINEAS[s]},
             "local_casa": {kk: (round(v, 2) if isinstance(v, float) else v) for kk, v in e["local_casa"].items() if kk not in ("f", "a")},
             "visita_fuera": {kk: (round(v, 2) if isinstance(v, float) else v) for kk, v in e["visita_fuera"].items() if kk not in ("f", "a")}}
        for kk in ("ult_favor", "ult_contra", "ult_total"):
            o["local_casa"][kk] = [round(x, 1) for x in e["local_casa"].get(kk, [])]; o["visita_fuera"][kk] = [round(x, 1) for x in e["visita_fuera"].get(kk, [])]
        if s in PERFIL_LINEAS_EQ:
            ke = k / 2.0
            o["lineas_local"] = {str(L): round(_p_over(eh, ke, L), 4) for L in PERFIL_LINEAS_EQ[s]}
            o["lineas_visit"] = {str(L): round(_p_over(ea, ke, L), 4) for L in PERFIL_LINEAS_EQ[s]}
        out[s] = o
    return out

print("✅ Perfil por sede listo")
