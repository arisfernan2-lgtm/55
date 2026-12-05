# ══════════════════════════════════════════════════════════════════════════
# CELDA 61 — LIGAS SUDAMERICANAS (API-Football · v3.football.api-sports.io)
# ══════════════════════════════════════════════════════════════════════════
# Suma Brasileirão, Liga Profesional (Argentina) y Liga BetPlay (Colombia) al mismo flujo que las ligas de football-data:
# histórico para el modelo, calendario, cuotas por casa y comparación. Con el plan gratis (100 llamadas/día) NO hay
# córners/tarjetas/tiros se bajan por partido (1 llamada c/u) solo para los equipos que juegan pronto y se guardan en apif_stats.json
# (junto a tus boletos): lo ya bajado no se vuelve a pedir, así que la cobertura crece con cada ejecución.
# Ejecuta una vez  apif_diagnostico()  para ver tu plan, las llamadas restantes y qué temporadas te deja leer.
import os, json
from zoneinfo import ZoneInfo
APIF_KEY = os.environ.get("APIFOOTBALL_KEY") or ""
APIF_BASE = "https://v3.football.api-sports.io"
APIF_LEAGUES = {"BRA": (71, "Brasileirão Série A"), "ARG": (128, "Liga Profesional (Argentina)"), "COL": (239, "Liga BetPlay (Colombia)")}
APIF_CFG = {"temporadas": 2, "odds": True, "max_odds_calls": 15, "ttl_actual_min": 360, "ttl_pasada_min": 10080, "ttl_odds_min": 180,
            "stats": True, "max_stats_calls": 35, "stats_por_equipo": 12}
APIF_ACTIVO = False   # ← pon True solo si tu plan de API-Football incluye la temporada actual (el gratis solo da 2022-2024)
APIF_CASAS = {}
_APIF = {"restantes": None, "avisos": set(), "fx": None, "hist": None}
_LON = ZoneInfo("Europe/London")

def _apif_aviso(msg):
    if msg not in _APIF["avisos"]:
        _APIF["avisos"].add(msg); print("  ⚠ API-Football:", msg)

def _apif_get(path, params, key, ttl):
    txt = _cache_get(key, ttl)
    if txt is None:
        if not APIF_KEY:
            _apif_aviso("falta la clave (APIF_KEY / variable APIFOOTBALL_KEY)"); return None
        if _APIF["restantes"] is not None and _APIF["restantes"] <= 3:
            _apif_aviso("te quedan casi 0 llamadas hoy; dejo de consultar"); return None
        try:
            r = requests.get(APIF_BASE + path, headers={"x-apisports-key": APIF_KEY}, params=params, timeout=30)
        except requests.RequestException as e:
            _apif_aviso(f"sin conexión ({type(e).__name__})"); return None
        rem = r.headers.get("x-ratelimit-requests-remaining")
        if rem is not None and str(rem).isdigit():
            _APIF["restantes"] = int(rem)
        if r.status_code != 200:
            _apif_aviso(f"HTTP {r.status_code} en {path}"); return None
        try:
            j = r.json()
        except Exception:
            _apif_aviso("respuesta no válida"); return None
        if j.get("errors"):
            _apif_aviso(f"{path} {params}: {j['errors']}"); return None
        txt = r.text; _cache_set(key, txt); LAST_UPDATED["api-football"] = datetime.now()
    try:
        return json.loads(txt)
    except Exception:
        return None

def _apif_filas():
    """Todos los partidos (jugados y por jugar) de las ligas, temporada actual y anteriores. 1 llamada por liga-temporada."""
    if _APIF["fx"] is not None:
        return _APIF["fx"]
    Y = datetime.now().year; filas = []
    for code, (lid, nombre) in APIF_LEAGUES.items():
        ok = 0
        for k in range(APIF_CFG["temporadas"]):
            s = Y - k
            j = _apif_get("/fixtures", {"league": lid, "season": s}, f"apif_fx_{lid}_{s}",
                          APIF_CFG["ttl_actual_min"] if k == 0 else APIF_CFG["ttl_pasada_min"])
            for it in (j or {}).get("response", []):
                try:
                    ts = pd.Timestamp(it["fixture"]["date"]).tz_convert(_LON)
                    filas.append({"code": code, "lid": lid, "liga": nombre, "season": str(s), "id": it["fixture"]["id"],
                                  "dia": ts.strftime("%Y-%m-%d"), "hora": ts.strftime("%H:%M"),
                                  "utc": pd.Timestamp(it["fixture"]["date"]).tz_convert("UTC").strftime("%Y-%m-%d"),
                                  "home": it["teams"]["home"]["name"], "away": it["teams"]["away"]["name"],
                                  "st": it["fixture"]["status"]["short"], "hid": it["teams"]["home"].get("id"), "aid": it["teams"]["away"].get("id"),
                                  "ref": (it["fixture"].get("referee") or "").split(",")[0].strip() or None, "gh": it["goals"]["home"], "ga": it["goals"]["away"]})
                    ok += 1
                except Exception:
                    continue
        print(f"  🌎 {nombre}: {ok} partidos")
    _APIF["fx"] = filas
    if APIF_CFG["stats"]:
        try:
            _apif_completar_stats(filas)
        except Exception as e:
            print(f"  ⚠ API-Football (estadísticas): {type(e).__name__}: {str(e)[:120]}")
    return filas

def _ruta_apif_stats():
    return os.path.join(os.path.dirname(BOLETOS_CFG["ruta"]), "apif_stats.json")

def _apif_leer_stats():
    try:
        return json.load(open(_ruta_apif_stats(), encoding="utf-8"))
    except Exception:
        return {}

_APIF_TIPOS = {"Corner Kicks": "c", "Total Shots": "s", "Shots on Goal": "st", "Fouls": "f", "Yellow Cards": "y", "Red Cards": "r"}

def _apif_parse_stats(j, hid, aid):
    out = {}
    for blk in (j or {}).get("response", []):
        lado = "h" if blk["team"]["id"] == hid else "a" if blk["team"]["id"] == aid else None
        if lado is None:
            continue
        for st in blk.get("statistics", []):
            k = _APIF_TIPOS.get(st.get("type"))
            if k is None:
                continue
            v = st.get("value")
            try:
                v = float(v) if v is not None else (0.0 if k in ("y", "r", "f") else None)
            except (TypeError, ValueError):
                v = None
            if v is not None:
                out[lado + k] = v
    return out

def _apif_completar_stats(filas):
    """Baja estadísticas (córners, tarjetas, tiros, faltas) de los últimos partidos de los equipos que juegan pronto. Se guardan en disco."""
    S = _apif_leer_stats(); hoy = pd.Timestamp.now().strftime("%Y-%m-%d"); lim = (pd.Timestamp.now() + pd.Timedelta(days=globals().get("DAYS_AHEAD", 7))).strftime("%Y-%m-%d")
    prox = sorted([f for f in filas if f["st"] in ("NS", "TBD") and hoy <= f["dia"] <= lim], key=lambda f: f["dia"])
    jug = {}
    for f in filas:
        if f["st"] in ("FT", "AET", "PEN"):
            for tid in (f["hid"], f["aid"]):
                jug.setdefault((f["code"], tid), []).append(f)
    for L in jug.values():
        L.sort(key=lambda f: f["dia"], reverse=True)
    equipos = []
    for f in prox:
        for tid in (f["hid"], f["aid"]):
            if (f["code"], tid) not in equipos:
                equipos.append((f["code"], tid))
    cola, vistos = [], set()
    for d in range(APIF_CFG["stats_por_equipo"]):           # primero lo más reciente de TODOS los equipos, luego lo anterior
        for e in equipos:
            L = jug.get(e, [])
            if d < len(L) and L[d]["id"] not in vistos and str(L[d]["id"]) not in S:
                vistos.add(L[d]["id"]); cola.append(L[d])
    nuevas = 0
    for f in cola:
        if nuevas >= APIF_CFG["max_stats_calls"]:
            break
        j = _apif_get("/fixtures/statistics", {"fixture": f["id"]}, f"apif_st_{f['id']}", 10 ** 7)
        if j is None:
            if _APIF["restantes"] is not None and _APIF["restantes"] <= 3:
                break
            continue
        nuevas += 1
        d = _apif_parse_stats(j, f["hid"], f["aid"])
        if d or f["dia"] < (pd.Timestamp.now() - pd.Timedelta(days=3)).strftime("%Y-%m-%d"):
            S[str(f["id"])] = d                              # {} = la API no tiene estadísticas de ese partido: no insistir
    if nuevas:
        try:
            os.makedirs(os.path.dirname(_ruta_apif_stats()), exist_ok=True); json.dump(S, open(_ruta_apif_stats(), "w", encoding="utf-8"))
        except Exception as e:
            print(f"  ⚠ no pude guardar apif_stats.json: {e}")
    _APIF["stats"] = S
    cob = {}
    for e in equipos:
        cob[e] = sum(1 for f in jug.get(e, [])[:APIF_CFG["stats_por_equipo"]] if S.get(str(f["id"])))
    ok = sum(1 for v in cob.values() if v >= MIN_GAMES_CORNERS) if "MIN_GAMES_CORNERS" in globals() else 0
    print(f"  📊 Estadísticas: {nuevas} descargadas hoy · {len(S)} guardadas · equipos próximos con ≥{globals().get('MIN_GAMES_CORNERS', 12)} partidos con córners: {ok}/{len(equipos)}")

def _apif_hist():
    filas = [f for f in _apif_filas() if f["st"] in ("FT", "AET", "PEN") and f["gh"] is not None and f["ga"] is not None]
    if not filas:
        return pd.DataFrame()
    S = _APIF.get("stats") or {}
    K = {"HC": "hc", "AC": "ac", "HS": "hs", "AS": "as", "HST": "hst", "AST": "ast", "HF": "hf", "AF": "af", "HY": "hy", "AY": "ay", "HR": "hr", "AR": "ar"}
    df = pd.DataFrame([{"date": pd.Timestamp(f["dia"], tz="UTC"), "Referee": f["ref"], **{c: (S.get(str(f["id"])) or {}).get(k, np.nan) for c, k in K.items()}, "home": f["home"], "away": f["away"], "goals_h": int(f["gh"]), "goals_a": int(f["ga"]),
                        "league_code": f["code"], "Div": f["code"], "league": f["liga"], "season": f["season"]} for f in filas])
    for c in ["HTHG", "HTAG"] + list(globals().get("_ODDS_COLS", [])):
        df[c] = np.nan
    df["match_id"] = df["league_code"] + "_" + df["date"].dt.strftime("%Y%m%d") + "_" + df["home"] + "_" + df["away"]
    return df.drop_duplicates("match_id").sort_values("date").reset_index(drop=True)

def _apif_odds(prox):
    """Cuotas 1X2 y Más/Menos 2.5 por casa para los próximos partidos. {fixture_id: {casa: {'x12':[..],'ou':[..]}}}"""
    out = {}; calls = 0
    grupos = sorted({(f["code"], f["lid"], f["season"], f["utc"]) for f in prox}, key=lambda g: g[3])
    for code, lid, s, d in grupos:
        for bet in (1, 5):
            pag = 1
            while pag <= 3:
                if calls >= APIF_CFG["max_odds_calls"]:
                    return out
                j = _apif_get("/odds", {"league": lid, "season": s, "date": d, "bet": bet, "page": pag}, f"apif_odds_{lid}_{d}_{bet}_{pag}", APIF_CFG["ttl_odds_min"])
                calls += 1
                if not j:
                    break
                for it in j.get("response", []):
                    fid = it["fixture"]["id"]
                    for bk in it.get("bookmakers", []):
                        for b in bk.get("bets", []):
                            v = {x["value"]: x["odd"] for x in b.get("values", [])}
                            try:
                                if b["id"] == 1:
                                    o = [float(v["Home"]), float(v["Draw"]), float(v["Away"])]; out.setdefault(fid, {}).setdefault(bk["name"], {})["x12"] = o
                                elif b["id"] == 5:
                                    o = [float(v["Over 2.5"]), float(v["Under 2.5"])]; out.setdefault(fid, {}).setdefault(bk["name"], {})["ou"] = o
                            except (KeyError, ValueError, TypeError):
                                continue
                tot = (j.get("paging") or {}).get("total", 1)
                if pag >= int(tot or 1):
                    break
                pag += 1
    return out

def _apif_resumen(libros):
    mg = lambda o: round((sum(1.0 / x for x in o) - 1.0) * 100, 1)
    x12 = [{"c": n, "o": [round(v, 2) for v in d["x12"]], "mg": mg(d["x12"])} for n, d in libros.items() if d.get("x12") and min(d["x12"]) > 1]
    ou = [{"c": n, "o": [round(v, 2) for v in d["ou"]], "mg": mg(d["ou"])} for n, d in libros.items() if d.get("ou") and min(d["ou"]) > 1]
    x12.sort(key=lambda r: r["mg"]); ou.sort(key=lambda r: r["mg"])
    stat = lambda L, n, f: [round(f(r["o"][i] for r in L), 2) for i in range(n)] if L else None
    return {"x12": x12, "ou": ou, "avg": {"x12": stat(x12, 3, lambda g: sum(g) / len(x12)) if x12 else None, "ou": stat(ou, 2, lambda g: sum(g) / len(ou)) if ou else None},
            "max": {"x12": stat(x12, 3, max), "ou": stat(ou, 2, max)}}

def _apif_fixtures():
    hoy = pd.Timestamp.now().strftime("%Y-%m-%d"); lim = (pd.Timestamp.now() + pd.Timedelta(days=globals().get("DAYS_AHEAD", 7))).strftime("%Y-%m-%d")
    prox = [f for f in _apif_filas() if f["st"] in ("NS", "TBD") and hoy <= f["dia"] <= lim]
    odds = _apif_odds(prox) if (APIF_CFG["odds"] and prox) else {}
    out = []; APIF_CASAS.clear()
    for f in prox:
        mid = f"{f['code']}_{f['dia'].replace('-', '')}_{f['home']}_{f['away']}"
        best, avg = {}, {}
        if f["id"] in odds:
            c = _apif_resumen(odds[f["id"]]); APIF_CASAS[mid] = c
            for nm, src in (("max", best), ("avg", avg)):
                x, q = c[nm]["x12"], c[nm]["ou"]
                if x: src.update({"1": x[0], "X": x[1], "2": x[2]})
                if q: src.update({"over_2.5": q[0], "under_2.5": q[1]})
        out.append({"match_id": mid, "date": f["dia"], "time": f["hora"], "home": f["home"], "away": f["away"], "league_code": f["code"],
                    "league": f["liga"], "odds_best": best, "odds_avg": avg})
    print(f" 🌎 API-Football: {len(out)} partidos próximos ({len(APIF_CASAS)} con cuotas) · llamadas restantes hoy: {_APIF['restantes']}")
    return out

# Se engancha al flujo existente (idempotente: si re-ejecutas esta celda no se duplica)
if "_fduk_hist_orig" not in globals():
    _fduk_hist_orig = fetch_fduk_history
    _fduk_fx_orig = fetch_fduk_fixtures

def _usa_apif(codes):
    return APIF_ACTIVO and (codes is None or any(c in APIF_LEAGUES for c in codes))

def fetch_fduk_history(codes=None, seasons=None, force_refresh=False):
    df = _fduk_hist_orig(codes, seasons, force_refresh)
    if not _usa_apif(codes):
        return df
    try:
        ex = _apif_hist()
    except Exception as e:
        print(f"  ⚠ API-Football (histórico): {type(e).__name__}: {str(e)[:120]}"); return df
    if ex is None or ex.empty:
        return df
    return pd.concat([df, ex], ignore_index=True).sort_values("date").reset_index(drop=True)

def fetch_fduk_fixtures(codes=None):
    base = _fduk_fx_orig(codes)
    if not _usa_apif(codes):
        return base
    try:
        return base + _apif_fixtures()
    except Exception as e:
        print(f"  ⚠ API-Football (calendario): {type(e).__name__}: {str(e)[:120]}"); return base

def apif_diagnostico():
    """Revisa clave, plan, llamadas del día y qué temporadas puedes leer. Ejecútala una vez."""
    try:
        r = requests.get(APIF_BASE + "/status", headers={"x-apisports-key": APIF_KEY}, timeout=30); j = r.json()
        print("HTTP", r.status_code, "| errores:", j.get("errors")); resp = j.get("response") or {}
        if isinstance(resp, dict):
            print("Plan:", (resp.get("subscription") or {}).get("plan"), "| llamadas hoy:", (resp.get("requests") or {}))
    except Exception as e:
        print("No pude consultar /status:", e); return
    Y = datetime.now().year
    for code, (lid, nombre) in APIF_LEAGUES.items():
        for s in (Y, Y - 1):
            try:
                rr = requests.get(APIF_BASE + "/fixtures", headers={"x-apisports-key": APIF_KEY}, params={"league": lid, "season": s}, timeout=30); jj = rr.json()
                print(f"  {nombre} {s}: {jj.get('results')} partidos", jj.get("errors") or "")
            except Exception as e:
                print("  ", nombre, s, "error", e)

print("✅ Ligas sudamericanas (API-Football) listas — ejecuta apif_diagnostico() para comprobar tu plan")
