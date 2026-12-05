# ══════════════════════════════════════════════════════════════════════════
# CELDA 57 — SELECCIONES NACIONALES (amistosos, UEFA Nations League y demás partidos de selecciones)
# Fuente de resultados: github.com/martj42/international_results (todos los partidos internacionales desde 1872).
# Modelo propio: Poisson con ataque/defensa por selección, decaimiento temporal, peso por tipo de torneo y campo neutral.
# No hay cuotas históricas de selecciones aquí: la validación se hace contra la frecuencia, no contra el mercado.
# ══════════════════════════════════════════════════════════════════════════
import difflib
SEL_CFG = {"url": "https://raw.githubusercontent.com/martj42/international_results/master/results.csv",
           "anios": 8, "halflife": 1500.0, "reg": 0.5, "tope_goles": 6, "min_recientes": 5, "dias_recientes": 1460,
           "pesos": {"Friendly": 0.55, "mayor": 1.0, "clasif_nl": 0.9, "otro": 0.7},
           "ligas_espn": ["uefa.nations", "fifa.friendly"],          # añade más códigos de ESPN si quieres otros torneos
           "dias_adelante": None, "val_anios": 3, "val_bloque_dias": 120}
SEL_MANUAL = []   # partidos que quieras añadir a mano: ("2026-11-15", "Spain", "Switzerland", "UEFA Nations League", False)  ← False = no neutral
SEL_ALIAS = {"Czechia": "Czech Republic", "Türkiye": "Turkey", "Turkiye": "Turkey", "Côte d'Ivoire": "Ivory Coast", "Cote d'Ivoire": "Ivory Coast",
             "USA": "United States", "Korea Republic": "South Korea", "Republic of Korea": "South Korea", "IR Iran": "Iran", "Cabo Verde": "Cape Verde",
             "Congo DR": "DR Congo", "Bosnia-Herzegovina": "Bosnia and Herzegovina", "North Macedonia": "North Macedonia", "Ireland": "Republic of Ireland",
             "China": "China PR", "Eswatini": "Eswatini", "Curacao": "Curaçao", "Kyrgyz Republic": "Kyrgyzstan", "Hong Kong, China": "Hong Kong"}
_MAYOR = ("FIFA World Cup", "UEFA Euro", "Copa América", "African Cup of Nations", "AFC Asian Cup", "Gold Cup", "Confederations Cup", "CONCACAF Championship", "Oceania Nations Cup")

def fetch_selecciones():
    df = pd.read_csv(SEL_CFG["url"], parse_dates=["date"])
    df = df.dropna(subset=["home_score", "away_score"]).copy()
    df["date"] = df["date"].dt.tz_localize("UTC")
    df["neutral"] = df["neutral"].astype(str).str.upper().eq("TRUE")
    df = df.rename(columns={"home_team": "home", "away_team": "away", "home_score": "goals_h", "away_score": "goals_a"})
    df["goals_h"] = df["goals_h"].astype(int); df["goals_a"] = df["goals_a"].astype(int)
    print(f" 🌍 Selecciones: {len(df):,} partidos (hasta {df['date'].max().date()}), {len(set(df['home']) | set(df['away']))} selecciones")
    return df.sort_values("date").reset_index(drop=True)

def _peso_torneo(t):
    p = SEL_CFG["pesos"]
    if t == "Friendly":
        return p["Friendly"]
    if any(t.startswith(x) for x in _MAYOR) and "qualification" not in t:
        return p["mayor"]
    if "qualification" in t or "Nations League" in t:
        return p["clasif_nl"]
    return p["otro"]

def fit_selecciones(df, ref, anios=None, halflife=None, reg=None):
    from scipy.optimize import minimize
    anios = anios or SEL_CFG["anios"]; halflife = halflife or SEL_CFG["halflife"]; reg = SEL_CFG["reg"] if reg is None else reg
    d = df[(df["date"] < ref) & (df["date"] >= ref - pd.Timedelta(days=int(anios * 365)))]
    if len(d) < 500:
        return None
    age = (ref - d["date"]).dt.days.to_numpy(float)
    w = 0.5 ** (age / halflife) * d["tournament"].map(_peso_torneo).to_numpy(float)
    teams = pd.Index(sorted(set(d["home"]) | set(d["away"]))); n = len(teams)
    hi = teams.get_indexer(d["home"]); ai = teams.get_indexer(d["away"])
    cap = SEL_CFG["tope_goles"]; yh = np.minimum(d["goals_h"].to_numpy(float), cap); ya = np.minimum(d["goals_a"].to_numpy(float), cap)
    nh = (~d["neutral"].to_numpy()).astype(float)
    def f(th):
        mu, hfa = th[0], th[1]; att, dfn = th[2:2 + n], th[2 + n:]
        eh = mu + hfa * nh + att[hi] - dfn[ai]; ea = mu + att[ai] - dfn[hi]
        lh, la = np.exp(eh), np.exp(ea)
        nll = -np.sum(w * (yh * eh - lh + ya * ea - la)) + reg * (np.sum(att ** 2) + np.sum(dfn ** 2))
        gh = w * (yh - lh); ga = w * (ya - la)
        g = np.zeros_like(th); g[0] = -(gh.sum() + ga.sum()); g[1] = -(gh * nh).sum()
        g[2:2 + n] = -(np.bincount(hi, gh, n) + np.bincount(ai, ga, n)) + 2 * reg * att
        g[2 + n:] = (np.bincount(ai, gh, n) + np.bincount(hi, ga, n)) + 2 * reg * dfn
        return nll, g
    th0 = np.zeros(2 + 2 * n); th0[0] = 0.2
    r = minimize(f, th0, jac=True, method="L-BFGS-B", options={"maxiter": 500})
    th = r.x; att, dfn = th[2:2 + n], th[2 + n:]
    rec = d[d["date"] >= ref - pd.Timedelta(days=SEL_CFG["dias_recientes"])]
    cnt = pd.concat([rec["home"], rec["away"]]).value_counts()
    wr = pd.Series(w, index=d.index)
    m = {"teams": teams, "att": att, "dfn": dfn, "mu": float(th[0]), "hfa": float(th[1]), "n_matches": int(len(d)),
         "recientes": cnt.reindex(teams).fillna(0).to_numpy(), "rho": 0.0}
    # rho de Dixon-Coles por búsqueda en rejilla (partidos de los últimos 4 años)
    rr = d[d["date"] >= ref - pd.Timedelta(days=1460)]
    lh = np.exp(m["mu"] + m["hfa"] * (~rr["neutral"].to_numpy()) + att[teams.get_indexer(rr["home"])] - dfn[teams.get_indexer(rr["away"])])
    la = np.exp(m["mu"] + att[teams.get_indexer(rr["away"])] - dfn[teams.get_indexer(rr["home"])])
    gh = np.minimum(rr["goals_h"].to_numpy(), 10); ga = np.minimum(rr["goals_a"].to_numpy(), 10); best = (None, -1e18)
    for rho in np.arange(-0.15, 0.031, 0.02):
        try:
            M = score_matrices(lh, la, float(rho))
        except Exception:
            continue                                  # rho no admisible para algún partido con λ muy altos
        ll = float(np.log(np.clip(M[np.arange(len(rr)), gh, ga], 1e-12, 1)).sum())
        if ll > best[1]:
            best = (float(rho), ll)
    m["rho"] = best[0] if best[0] is not None else 0.0
    return m

def predecir_selecciones(m, homes, aways, neutral):
    ix = m["teams"]; hi = ix.get_indexer(list(homes)); ai = ix.get_indexer(list(aways))
    ok = (hi >= 0) & (ai >= 0)
    hi2, ai2 = np.where(ok, hi, 0), np.where(ok, ai, 0)
    nh = (~np.asarray(neutral, bool)).astype(float)
    lh = np.exp(m["mu"] + m["hfa"] * nh + m["att"][hi2] - m["dfn"][ai2]); la = np.exp(m["mu"] + m["att"][ai2] - m["dfn"][hi2])
    return lh, la, np.where(ok, m["recientes"][hi2], 0), np.where(ok, m["recientes"][ai2], 0), ok

def alinear_nombre_sel(n, conocidos):
    n = SEL_ALIAS.get(n, n)
    if n in conocidos:
        return n
    c = difflib.get_close_matches(n, list(conocidos), n=1, cutoff=0.86)
    return c[0] if c else None

def fetch_fixtures_selecciones(df):
    """Partidos próximos: ESPN (si responde) + lista manual SEL_MANUAL. Devuelve DataFrame date, hora, home, away, torneo, neutral."""
    import requests
    conocidos = set(df["home"]) | set(df["away"]); now = pd.Timestamp.now(tz="UTC"); dias = SEL_CFG["dias_adelante"] or DAYS_AHEAD
    rows = []
    hdr = {"User-Agent": "Mozilla/5.0"}
    for slug in SEL_CFG["ligas_espn"]:
        base = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}/scoreboard"
        vistos = set(); err = None; n_ok = 0
        for k in range(-1, int(dias) + 1):                       # un día por consulta: ESPN rechaza algunos rangos (400)
            dia = (now + pd.Timedelta(days=k)).strftime("%Y%m%d")
            try:
                r = requests.get(f"{base}?dates={dia}&limit=100", timeout=20, headers=hdr); r.raise_for_status(); n_ok += 1
                for ev in r.json().get("events", []):
                    if ev.get("id") in vistos or ev.get("status", {}).get("type", {}).get("completed"):
                        continue
                    vistos.add(ev.get("id")); comp = ev["competitions"][0]
                    h = next(c for c in comp["competitors"] if c["homeAway"] == "home")["team"]["displayName"]
                    a = next(c for c in comp["competitors"] if c["homeAway"] == "away")["team"]["displayName"]
                    rows.append({"dt": pd.Timestamp(ev["date"]).tz_convert("UTC") if pd.Timestamp(ev["date"]).tzinfo else pd.Timestamp(ev["date"], tz="UTC"),
                                 "home": h, "away": a, "torneo": "UEFA Nations League" if "nations" in slug else "Amistoso", "neutral": bool(comp.get("neutralSite", False))})
            except Exception as e:
                err = f"{type(e).__name__}: {str(e)[:90]}"
        if n_ok == 0:
            print(f"  ⚠ ESPN {slug} no respondió ({err}). Usa SEL_MANUAL para añadir los partidos a mano.")
        else:
            print(f"  📅 ESPN {slug}: {len(vistos)} partidos próximos")
    for f in SEL_MANUAL:
        rows.append({"dt": pd.Timestamp(f[0], tz="UTC") + pd.Timedelta(hours=12), "home": f[1], "away": f[2], "torneo": f[3] if len(f) > 3 else "Amistoso", "neutral": bool(f[4]) if len(f) > 4 else False})
    out = []; sin = set()
    for r in rows:
        h, a = alinear_nombre_sel(r["home"], conocidos), alinear_nombre_sel(r["away"], conocidos)
        if h is None or a is None:
            sin.add(r["home"] if h is None else r["away"]); continue
        out.append({**r, "home": h, "away": a})
    if sin:
        print("  ⚠ Selecciones sin equivalente en el histórico (se omiten):", ", ".join(sorted(sin)))
    f = pd.DataFrame(out)
    if f.empty:
        return f
    return f.drop_duplicates(["home", "away", "torneo"]).assign(date=lambda x: x["dt"].dt.normalize(), hora=lambda x: x["dt"].dt.strftime("%H:%M UTC")).sort_values("dt").reset_index(drop=True)


# ───────── Estadísticas por partido (corners, tarjetas, tiros, faltas) desde ESPN ─────────
# El histórico de selecciones solo trae goles. ESPN publica el "boxscore" de cada partido; se descarga una vez y se guarda en caché
# (junto a tus boletos) para que cada corrida solo baje lo nuevo. Si ESPN no responde, el sistema sigue solo con goles.
SEL_STATS_CFG = {"dias": 540, "max_nuevos": 350, "pausa": 0.12, "torneos": ("Friendly", "UEFA Nations League"),
                 "slugs": ["uefa.nations", "fifa.friendly"],
                 "mapa": {"wonCorners": "C", "yellowCards": "Y", "redCards": "R", "shotsOnTarget": "ST", "totalShots": "S", "foulsCommitted": "F"}}
SEL_DF = None          # histórico de selecciones (con estadísticas si se pudieron bajar); lo usan la liquidación y las atajadas
_STAT_COLS = ["HC", "AC", "HST", "AST", "HS", "AS", "HF", "AF", "HY", "AY", "HR", "AR"]

def _num(x):
    try:
        return float(str(x).replace("%", "").strip())
    except Exception:
        return np.nan

def _parse_summary(js):
    """Devuelve {'home': nombre, 'away': nombre, 'H': {C:..,Y:..}, 'A': {...}} o None."""
    teams = (js.get("boxscore") or {}).get("teams") or []
    if len(teams) != 2:
        return None
    out = {}
    for t in teams:
        ha = t.get("homeAway"); nm = (t.get("team") or {}).get("displayName")
        st = {x.get("name"): _num(x.get("displayValue", x.get("value"))) for x in (t.get("statistics") or [])}
        if ha not in ("home", "away"):
            return None
        out["home" if ha == "home" else "away"] = nm
        out["H" if ha == "home" else "A"] = {v: st.get(k, np.nan) for k, v in SEL_STATS_CFG["mapa"].items()}
    return out if out.get("home") and out.get("away") else None

def descargar_stats_selecciones(df):
    import requests, time
    ruta = os.path.join(os.path.dirname(BOLETOS_CFG["ruta"]), "stats_selecciones.json"); hdr = {"User-Agent": "Mozilla/5.0"}
    try:
        db = json.load(open(ruta, encoding="utf-8")) if os.path.exists(ruta) else {}
    except Exception:
        db = {}
    db.setdefault("eventos", {}); db.setdefault("dias", {})
    now = pd.Timestamp.now(tz="UTC")
    rec = df[(df["date"] >= now - pd.Timedelta(days=SEL_STATS_CFG["dias"])) & df["tournament"].isin(SEL_STATS_CFG["torneos"])]
    fechas = sorted({d.strftime("%Y%m%d") for d in rec["date"]}); nuevos = 0; errores = 0; fallos = []
    for slug in SEL_STATS_CFG["slugs"]:
        base = f"https://site.api.espn.com/apis/site/v2/sports/soccer/{slug}"
        for dia in fechas:
            clave = f"{slug}|{dia}"
            if clave in db["dias"] or nuevos >= SEL_STATS_CFG["max_nuevos"]:
                continue
            try:
                r = requests.get(f"{base}/scoreboard?dates={dia}&limit=100", timeout=20, headers=hdr); r.raise_for_status()
                evs = [e for e in r.json().get("events", []) if e.get("status", {}).get("type", {}).get("completed")]
                for e in evs:
                    eid = str(e.get("id"))
                    if eid in db["eventos"]:
                        continue
                    time.sleep(SEL_STATS_CFG["pausa"])
                    rs = requests.get(f"{base}/summary?event={eid}", timeout=20, headers=hdr); rs.raise_for_status()
                    p = _parse_summary(rs.json())
                    if p:
                        db["eventos"][eid] = {"fecha": dia, **p}; nuevos += 1
                db["dias"][clave] = 1
            except Exception as ex:
                errores += 1; fallos.append(f"{type(ex).__name__}: {str(ex)[:70]}")
                if errores >= 8:
                    break
        if errores >= 8:
            break
    try:
        os.makedirs(os.path.dirname(ruta), exist_ok=True); json.dump(db, open(ruta, "w", encoding="utf-8"), ensure_ascii=False)
    except Exception as ex:
        print("  ⚠ no pude guardar el caché de estadísticas:", ex)
    conocidos = set(df["home"]) | set(df["away"]); d = df.copy()
    for c in _STAT_COLS:
        d[c] = np.nan
    idx = {(r.home, r.away, r.date.strftime("%Y%m%d")): i for i, r in zip(d.index, d.itertuples())}
    unidos = 0
    for ev in db["eventos"].values():
        h, a = alinear_nombre_sel(ev["home"], conocidos), alinear_nombre_sel(ev["away"], conocidos)
        if h is None or a is None:
            continue
        f0 = pd.Timestamp(ev["fecha"], tz="UTC")
        for dd in (0, -1, 1):
            k = (h, a, (f0 + pd.Timedelta(days=dd)).strftime("%Y%m%d")); k2 = (a, h, k[2]); sw = False
            i = idx.get(k)
            if i is None and idx.get(k2) is not None:
                i = idx[k2]; sw = True
            if i is None:
                continue
            H, A = (ev["A"], ev["H"]) if sw else (ev["H"], ev["A"])
            for st, hc, ac in (("C", "HC", "AC"), ("Y", "HY", "AY"), ("R", "HR", "AR"), ("ST", "HST", "AST"), ("S", "HS", "AS"), ("F", "HF", "AF")):
                d.at[i, hc] = H.get(st, np.nan); d.at[i, ac] = A.get(st, np.nan)
            unidos += 1; break
    for hy, hr in (("HY", "HR"), ("AY", "AR")):                    # si hay amarillas pero ESPN no reporta rojas, cuenta 0
        d.loc[d[hy].notna() & d[hr].isna(), hr] = 0.0
    msg = f" 📊 Estadísticas de selecciones: {unidos} partidos con datos ({nuevos} nuevos)"
    if fallos:
        msg += f" · ⚠ {len(fallos)} consultas fallaron ({fallos[0]})"
    print(msg)
    if unidos == 0:
        print("   ℹ Sin estadísticas: corners, tarjetas y atajadas de selecciones no estarán disponibles (los consejos de goles y resultado sí).")
    return d

def cargar_selecciones(stats=True):
    global SEL_DF
    df = fetch_selecciones()
    if stats:
        try:
            df = descargar_stats_selecciones(df)
        except Exception as e:
            print(f"  ⚠ Estadísticas de selecciones no disponibles: {type(e).__name__}: {str(e)[:100]}")
    for c in _STAT_COLS:
        if c not in df.columns:
            df[c] = np.nan
    df["league_code"] = "SEL"; SEL_DF = df
    return df

def perfil_selecciones(df, fx_rows):
    """Perfil (corners, tarjetas, tiros a puerta…) de selecciones con el mismo motor que los clubes. Como las selecciones juegan pocos
    partidos 'en casa', cada partido entra dos veces (una por equipo) sin distinguir sede: lo que importa es el equipo, no el estadio."""
    cols = ["HST", "AST", "HS", "AS", "HC", "AC", "HF", "AF", "HY", "AY", "HR", "AR"]
    sub = df[df[cols].notna().any(axis=1)].copy()
    if len(sub) < 80:
        return {}
    sw = sub.rename(columns={"home": "away", "away": "home", "goals_h": "goals_a", "goals_a": "goals_h", **{a: b for a, b in zip(cols[0::2] + cols[1::2], cols[1::2] + cols[0::2])}})
    # el rename anterior intercambia H*/A*; se quita la copia espejo de la fecha duplicada manteniendo ambas orientaciones
    sym = pd.concat([sub, sw[sub.columns]], ignore_index=True).sort_values("date").reset_index(drop=True); sym["league_code"] = "SEL"
    idx = PerfilIndex(sym); now = pd.Timestamp.now(tz="UTC"); PERFIL_CACHE.clear(); res = []
    for (h, a) in fx_rows:
        try:
            res.append(perfil_partido(sym, idx, h, a, now, lg="SEL"))
        except Exception:
            res.append({})
    return res

def analizar_selecciones(df, fx, m):
    now = pd.Timestamp.now(tz="UTC")
    if fx is None or fx.empty:
        return []
    lh, la, nh, na, ok = predecir_selecciones(m, fx["home"], fx["away"], fx["neutral"])
    M = score_matrices(lh, la, m["rho"]); P = market_probs(M); out = []
    tb = df.assign(HC=np.nan, AC=np.nan, HY=np.nan, AY=np.nan, HR=np.nan, AR=np.nan, league_code="SEL")
    for i, r in enumerate(fx.itertuples()):
        if not ok[i]:
            print(f"  ⚠ Sin datos recientes suficientes: {r.home} vs {r.away}"); continue
        if min(nh[i], na[i]) < SEL_CFG["min_recientes"]:
            print(f"  ⚠ Muestra baja ({int(min(nh[i], na[i]))} partidos en 4 años): {r.home} vs {r.away}")
        ts = top_scores(M[i], 1)[0]; conf = round(float(min(1.0, min(nh[i], na[i]) / 20.0) * 100), 1)
        def rt(t):
            j = m["teams"].get_loc(t); return {"ataque": round(float(np.exp(m["att"][j])), 2), "defensa": round(float(np.exp(m["dfn"][j])), 2)}
        try:
            tl, tv = team_trends(tb, r.home), team_trends(tb, r.away)
        except Exception:
            tl, tv = {"n": 0}, {"n": 0}
        pk = lambda k: round(float(P[k][i]), 4)
        out.append({"id": f"SEL_{r.date.strftime('%Y%m%d')}_{r.home}_{r.away}", "fecha": r.date.strftime("%Y-%m-%d"), "hora": r.hora,
                    "liga": f"Selecciones · {r.torneo}", "local": r.home, "visitante": r.away, "partido": f"{r.home} vs {r.away}",
                    "neutral": bool(r.neutral), "rating": {"local": rt(r.home), "visitante": rt(r.away)},
                    "lambda_local": round(float(lh[i]), 4), "lambda_visit": round(float(la[i]), 4), "rho": m["rho"], "confianza": conf,
                    "mercado_usado": False, "margen_1x2_pct": None,
                    "prob": {"local": pk("L"), "empate": pk("X"), "visitante": pk("V"), "o15": pk("O15"), "o25": pk("O25"), "o35": pk("O35"), "btts": pk("BTTS"),
                             "u25": pk("U25"), "x1": pk("1X"), "x2": pk("X2"), "d12": pk("12"), "dnb_l": pk("DNB_L"), "dnb_v": pk("DNB_V")},
                    "prob_modelo_puro": {"local": pk("L"), "empate": pk("X"), "visitante": pk("V"), "o25": pk("O25"), "btts": pk("BTTS")},
                    "marcador_top": f"{ts[0]} ({round(ts[1] * 100, 1)}%)", "corners": {"estado": "DATOS INSUFICIENTES"},
                    "ah": ah_tabla(M[i]), "tendencias": {"local": tl, "visitante": tv}, "apuestas": [],
                    "nota": "Selección: modelo propio (sin cuotas). Las alineaciones, rotaciones en amistosos y la motivación pesan mucho más que en clubes y el modelo no las ve."})
    return out

def tabla_selecciones(df, m, ref=None):
    ref = ref or pd.Timestamp.now(tz="UTC"); rec = df[df["date"] >= ref - pd.Timedelta(days=SEL_CFG["dias_recientes"])]
    cnt = pd.concat([rec["home"], rec["away"]]).value_counts(); filas = []
    tb = df.assign(HC=np.nan, AC=np.nan, HY=np.nan, AY=np.nan, HR=np.nan, AR=np.nan, league_code="SEL")
    for j, t in enumerate(m["teams"]):
        n = int(cnt.get(t, 0))
        if n < SEL_CFG["min_recientes"]:
            continue
        try:
            tr = team_trends(tb, t, 10)
        except Exception:
            tr = {"n": 0}
        filas.append({"equipo": t, "liga": "Selecciones", "ataque": round(float(np.exp(m["att"][j])), 3), "defensa": round(float(np.exp(m["dfn"][j])), 3),
                      "att_log": round(float(m["att"][j]), 4), "dfn_log": round(float(m["dfn"][j]), 4), "confianza": round(min(1.0, n / 20.0) * 100, 0),
                      "partidos_4a": n, **{k: v for k, v in tr.items()}})
    return filas

def _ece_sel(p, y, bins=10):
    p = np.asarray(p, float); y = np.asarray(y, float); idx = np.minimum((p * bins).astype(int), bins - 1); e = 0.0; tab = []
    for b in range(bins):
        k = idx == b
        if k.sum() >= 20:
            e += k.mean() * abs(p[k].mean() - y[k].mean()); tab.append([round(float(p[k].mean()), 3), round(float(y[k].mean()), 3), int(k.sum())])
    return float(e), tab

def validar_selecciones(df, reg=None):
    """Walk-forward: ajusta con datos anteriores a cada bloque y predice el bloque. Compara con la frecuencia histórica (sin cuotas de mercado)."""
    tmax = df["date"].max(); t = tmax - pd.Timedelta(days=int(SEL_CFG["val_anios"] * 365)); filas = []
    while t < tmax:
        t2 = t + pd.Timedelta(days=SEL_CFG["val_bloque_dias"]); m = fit_selecciones(df, t, reg=reg)
        blk = df[(df["date"] >= t) & (df["date"] < t2)]
        if m is not None and len(blk):
            lh, la, nh, na, ok = predecir_selecciones(m, blk["home"], blk["away"], blk["neutral"])
            keep = ok & (np.minimum(nh, na) >= SEL_CFG["min_recientes"]); b = blk[keep]
            if len(b):
                M = score_matrices(lh[keep], la[keep], m["rho"]); P = market_probs(M); tr = df[df["date"] < t]
                trn = tr[tr["date"] >= t - pd.Timedelta(days=1460)]
                fr = {nv: np.array([((trn["goals_h"] > trn["goals_a"]) & (trn["neutral"] == nv)).mean(), ((trn["goals_h"] == trn["goals_a"]) & (trn["neutral"] == nv)).mean(),
                                    ((trn["goals_h"] < trn["goals_a"]) & (trn["neutral"] == nv)).mean()]) for nv in (False, True)}
                for nv in (False, True):
                    s = trn["neutral"] == nv; fr[nv] = fr[nv] / max(fr[nv].sum(), 1e-9) if s.sum() else np.array([.45, .25, .30])
                g = b["goals_h"].to_numpy() + b["goals_a"].to_numpy()
                filas.append(pd.DataFrame({"torneo": b["tournament"].to_numpy(), "res": np.where(b["goals_h"] > b["goals_a"], 0, np.where(b["goals_h"] == b["goals_a"], 1, 2)),
                    "pL": P["L"], "pX": P["X"], "pV": P["V"], "fL": [fr[x][0] for x in b["neutral"]], "fX": [fr[x][1] for x in b["neutral"]], "fV": [fr[x][2] for x in b["neutral"]],
                    "o25": (g > 2.5).astype(float), "po25": P["O25"], "fo25": (tr[tr["date"] >= t - pd.Timedelta(days=1460)].eval("goals_h+goals_a") > 2.5).mean(),
                    "btts": ((b["goals_h"] > 0) & (b["goals_a"] > 0)).astype(float).to_numpy(), "pb": P["BTTS"],
                    "fb": ((trn["goals_h"] > 0) & (trn["goals_a"] > 0)).mean()}))
        t = t2
    if not filas:
        return None
    R = pd.concat(filas, ignore_index=True); eps = 1e-9; k = np.arange(len(R)); out = {}
    def z(d):
        return float(d.mean() / (d.std(ddof=1) / np.sqrt(len(d)))) if len(d) > 1 and d.std() > 0 else 0.0
    def ver(nombre, lm, lb, ece, tab):
        d = lm - lb; r = {"nombre": nombre, "n": int(len(lm)), "logloss_modelo": round(float(lm.mean()), 4), "logloss_frecuencia": round(float(lb.mean()), 4),
                          "dif_vs_frecuencia": round(float(d.mean()), 4), "z_vs_frecuencia": round(z(d), 1), "ece": round(ece, 3), "logloss_mercado": None, "dif_vs_mercado": None, "z_vs_mercado": None, "calibracion": tab}
        if d.mean() < 0 and z(d) < -2 and ece <= 0.03:
            r["veredicto"], r["motivo"] = "EN OBSERVACIÓN", "Mejora a la frecuencia histórica y está calibrado, pero no hay cuotas históricas de selecciones para compararlo con el mercado."
        else:
            r["veredicto"], r["motivo"] = "NO USAR", "No mejora a la frecuencia histórica o está mal calibrado."
        return r
    p3 = np.stack([R["pL"], R["pX"], R["pV"]], 1); f3 = np.stack([R["fL"], R["fX"], R["fV"]], 1); res = R["res"].to_numpy()
    oh = np.zeros_like(p3); oh[k, res] = 1; e1, t1 = _ece_sel(p3.ravel(), oh.ravel())
    out["1x2"] = ver("Resultado 1X2", -np.log(np.clip(p3[k, res], eps, 1)), -np.log(np.clip(f3[k, res], eps, 1)), e1, t1)
    for key, nom, y, p, fb in (("ou25", "Over/Under 2.5 goles", R["o25"].to_numpy(), R["po25"].to_numpy(), R["fo25"].to_numpy()), ("btts", "Ambos marcan", R["btts"].to_numpy(), R["pb"].to_numpy(), R["fb"].to_numpy())):
        p = np.clip(p, eps, 1 - eps); fb = np.clip(fb, eps, 1 - eps); e, tb_ = _ece_sel(p, y)
        out[key] = ver(nom, -(y * np.log(p) + (1 - y) * np.log(1 - p)), -(y * np.log(fb) + (1 - y) * np.log(1 - fb)), e, tb_)
    for torneo, key in (("Friendly", "1x2 · amistosos"), ("UEFA Nations League", "1x2 · Nations League")):
        s = (R["torneo"] == torneo).to_numpy()
        if s.sum() >= 100:
            out[key] = ver(f"1X2 solo {torneo}", -np.log(np.clip(p3[k[s], res[s]], eps, 1)), -np.log(np.clip(f3[k[s], res[s]], eps, 1)), e1, [])
    return {"generado": datetime.now().isoformat(timespec="seconds"), "n": int(len(R)), "periodo": f"{(tmax - pd.Timedelta(days=int(SEL_CFG['val_anios'] * 365))).date()} → {tmax.date()}",
            "mercados": out, "nota": "Selecciones: la validación es solo contra la frecuencia histórica (no hay cuotas históricas). Ninguna línea puede ser 'APTO' sin compararse con el mercado."}

def resultados_selecciones(df, dias=30):
    now = pd.Timestamp.now(tz="UTC"); d = df[df["date"] >= now.normalize() - pd.Timedelta(days=dias)]
    cols = ["HC", "AC", "HST", "AST", "HS", "AS", "HF", "AF", "HY", "AY", "HR", "AR"]
    nn = lambda v: None if pd.isna(v) else float(v)
    return [{"fecha": r["date"].strftime("%Y-%m-%d"), "local": r["home"], "visitante": r["away"], "gh": int(r["goals_h"]), "ga": int(r["goals_a"]),
             **{c: (nn(r[c]) if c in d.columns else None) for c in cols}, "hh": None, "ha": None} for _, r in d.iterrows()]

def agregar_selecciones(analisis, history=None, refrescar_validacion=False):
    df = SEL_DF if SEL_DF is not None else cargar_selecciones(); ref = pd.Timestamp.now(tz="UTC"); m = fit_selecciones(df, ref)
    if m is None:
        print(" ⚠ Selecciones: datos insuficientes"); return analisis
    print(f" 🌍 Modelo de selecciones: {m['n_matches']:,} partidos, {len(m['teams'])} equipos, rho {m['rho']:.2f}, ventaja de local {np.exp(m['hfa']):.2f}×")
    fx = fetch_fixtures_selecciones(df); mm = analizar_selecciones(df, fx, m)
    if mm:
        perfiles = perfil_selecciones(df, [(x["local"], x["visitante"]) for x in mm]) or [{} for _ in mm]
        for x, pf in zip(mm, perfiles):
            x["perfil"] = pf or {}; x["consejos"] = consejos_partido(x, x["perfil"]); niv = [c["nivel"] for c in x["consejos"]]
            x["veredicto"] = ("Hay escenarios consistentes" if ("Alta" in niv or "Valor" in niv) else "Solo escenarios de confianza media" if niv else "Sin escenario claro: mejor pasar")
        print(f" 💡 Selecciones: perfil de corners/tarjetas/tiros en {sum(bool(x['perfil']) for x in mm)} de {len(mm)} partidos; consejos en {sum(bool(x['consejos']) for x in mm)}")
        dest = [{**c, "partido": x["partido"], "fecha": x["fecha"], "hora": x["hora"], "liga": x["liga"], "local": x["local"], "visitante": x["visitante"]}
                for x in mm for c in x["consejos"][:2] if c["nivel"] in ("Alta", "Valor")]
        todos = (analisis.get("consejos") or []) + dest
        todos.sort(key=lambda c: ({"Valor": 0, "Alta": 1}[c["nivel"]], -c["prob"])); analisis["consejos"] = todos[:40]
    analisis["matches"] = sorted(analisis.get("matches", []) + mm, key=lambda x: (x["fecha"], x["hora"]))
    analisis["equipos_sel"] = tabla_selecciones(df, m)
    analisis["modelo_sel"] = {"mu": round(m["mu"], 4), "hfa": round(m["hfa"], 4), "rho": round(m["rho"], 4)}
    analisis["resultados_sel"] = resultados_selecciones(df)
    ruta = os.path.join(os.path.dirname(BOLETOS_CFG["ruta"]), "validacion_selecciones.json"); v = None
    try:
        if not refrescar_validacion and os.path.exists(ruta):
            v = json.load(open(ruta, encoding="utf-8"))
            if (datetime.now() - datetime.fromisoformat(v["generado"])).days >= 14:
                v = None
    except Exception:
        v = None
    if v is None:
        try:
            v = validar_selecciones(df)
            if v:
                os.makedirs(os.path.dirname(ruta), exist_ok=True); json.dump(v, open(ruta, "w", encoding="utf-8"), ensure_ascii=False)
        except Exception as e:
            print(" ⚠ validación de selecciones:", type(e).__name__, str(e)[:100])
    analisis["validacion_sel"] = v
    print(f" 🌍 Selecciones: {len(mm)} partidos próximos analizados, {len(analisis['equipos_sel'])} selecciones activas")
    if v:
        for kk, x in v["mercados"].items():
            print(f"   {x['nombre']:<28} {x['veredicto']:<15} logloss {x['logloss_modelo']} vs frecuencia {x['logloss_frecuencia']} (dif {x['dif_vs_frecuencia']}, z {x['z_vs_frecuencia']}) ECE {x['ece']}")
    return analisis

print("✅ Selecciones listas")
