# ══════════════════════════════════════════════════════════════════════════
# CELDA 29B — CALENDARIO DE RESPALDO (openfootball) para ver TODOS los partidos de la semana
# ══════════════════════════════════════════════════════════════════════════
# fixtures.csv de football-data solo trae la jornada "cercana" y a veces omite partidos entre semana.
# Este calendario completo (sin cuotas) se fusiona: los partidos sin cuotas se analizan con el modelo
# puro y se muestran en "Partidos"; solo los que tienen cuotas pueden marcar "valor".
OPENF = {"E0": "en.1", "E1": "en.2", "SP1": "es.1", "D1": "de.1", "I1": "it.1", "F1": "fr.1", "N1": "nl.1", "P1": "pt.1"}
OPENF_BASE = "https://raw.githubusercontent.com/openfootball/football.json/master"
_STOP = {"fc", "cf", "afc", "ac", "as", "ssc", "us", "ss", "sc", "sv", "fk", "vfl", "vfb", "tsg", "rb", "ud", "cd", "rc", "rcd", "ca",
         "calcio", "club", "de", "1899", "1909", "04", "05", "96", "98", "1.", "ssd", "bsc", "if", "ogc", "fortuna", "sport", "sporting"}

def _norm_team(s):
    import unicodedata
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    return " ".join(t for t in s.split() if t not in _STOP)

_ALIAS = {"internazionale milano": ("Inter",), "rcd espanyol de barcelona": ("Espanol", "Espanyol"),
          "paris saint germain": ("Paris SG",), "olympique lyonnais": ("Lyon",), "stade brestois 29": ("Brest",),
          "athletic club": ("Ath Bilbao", "Athletic Club"), "borussia monchengladbach": ("M'gladbach", "MGladbach"),
          "stade rennais 1901": ("Rennes",), "wolverhampton wanderers": ("Wolves",),
          "sporting clube de portugal": ("Sp Lisbon", "Sporting"), "nec": ("Nijmegen", "NEC"), "queens park rangers": ("QPR",)}

_ALIAS = {_norm_team(k): v for k, v in _ALIAS.items()}

def _score_team(n, v):
    import difflib
    if not n or not v:
        return 0.0
    if n == v:
        return 1.0
    tn, tv = set(n.split()), set(v.split())
    r = difflib.SequenceMatcher(None, n, v).ratio()
    if tn <= tv or tv <= tn:                 # "inter" ⊂ "internazionale milano"
        return 0.85 + 0.1 * r
    return r

def _map_league(names, known):
    """Asignación UNO A UNO entre nombres de openfootball y del histórico (evita que dos equipos caigan en el mismo)."""
    kn = {k: _norm_team(k) for k in known}
    cand = sorted(((_score_team(_norm_team(n), v), n, k) for n in names for k, v in kn.items()), reverse=True)
    res, usados = {}, set()
    for n in names:                                   # alias conocidos primero
        al = next((x for x in _ALIAS.get(_norm_team(n), ()) if x in kn and x not in usados), None)
        if al:
            res[n] = al; usados.add(al)
    for sc, n, k in cand:
        if sc < 0.6:
            break
        if n in res or k in usados:
            continue
        res[n] = k; usados.add(k)
    return res

def _season_tag(today=None):
    t = today or pd.Timestamp.now()
    y = t.year if t.month >= 7 else t.year - 1
    return f"{y}-{str(y + 1)[2:]}"

def fetch_fixtures_respaldo(history: pd.DataFrame, codes=None, days_ahead=None) -> list:
    """Partidos de los próximos `days_ahead` días desde openfootball, con nombres alineados al histórico."""
    codes = codes or list(FDUK_LEAGUES); days_ahead = days_ahead or DAYS_AHEAD
    hoy = pd.Timestamp.now().normalize(); lim = hoy + pd.Timedelta(days=days_ahead)
    out, sin_mapa = [], set()
    for code in codes:
        if code not in OPENF:
            continue
        try:
            r = requests.get(f"{OPENF_BASE}/{_season_tag()}/{OPENF[code]}.json", timeout=25)
            if r.status_code != 200:
                print(f"  ⚠️ calendario {code}: HTTP {r.status_code}"); continue
            ms = r.json().get("matches", [])
        except Exception as e:
            print(f"  ⚠️ calendario {code}: {e}"); continue
        known = history.loc[history["league_code"] == code, ["home", "away"]].stack().unique()
        mapa = _map_league({t for m in ms for t in (m["team1"], m["team2"])}, known)
        for m in ms:
            d = pd.to_datetime(m.get("date"), errors="coerce")
            if pd.isna(d) or d < hoy or d > lim or "score" in m:
                continue
            h, a = mapa.get(m["team1"]), mapa.get(m["team2"])
            if h is None or a is None:
                sin_mapa.add(m["team1"] if h is None else m["team2"]); continue
            out.append({"match_id": f"{code}_{d.strftime('%Y%m%d')}_{h}_{a}", "date": d.strftime("%Y-%m-%d"), "time": m.get("time", ""),
                        "home": h, "away": a, "league_code": code, "league": FDUK_LEAGUES.get(code, code),
                        "odds_best": {}, "odds_avg": {}})
    if sin_mapa:
        print(f"  ℹ️ equipos sin equivalente en el histórico (se omiten): {sorted(sin_mapa)}")
    return out

def _depurar_fixtures(allf, history, tol=3, conocidos=None):
    """Un mismo partido puede venir de dos calendarios con fechas distintas (football-data y openfootball) o seguir en la lista cuando ya se jugó.
    1) Mismo local-visitante a menos de `tol` días: se queda UNO (el de football-data, que trae cuotas; si no, el más temprano).
    2) Si el histórico ya tiene ese partido jugado cerca de esa fecha, se descarta."""
    jug = {}
    if history is not None and len(history):
        for (c, h, a), g in history.groupby(["league_code", "home", "away"])["date"]:
            jug[(c, h, a)] = [pd.Timestamp(x).tz_localize(None) if getattr(x, "tzinfo", None) else pd.Timestamp(x) for x in g]
    for k, ds in (conocidos or {}).items():     # partidos ya registrados antes con otra fecha ya pasada (aún no están en el histórico)
        jug.setdefault(k, []).extend(ds)
    out, vistos = [], {}
    for f in sorted(allf, key=lambda f: (0 if f.get("odds_best") or f.get("odds_avg") else 1, f["date"])):
        k = (f["league_code"], f["home"], f["away"]); d = pd.Timestamp(f["date"])
        if any(abs((d - x).days) <= tol for x in jug.get(k, [])):
            continue                                   # ya se jugó
        if any(abs((d - x).days) <= tol for x in vistos.get(k, [])):
            continue                                   # duplicado con otra fecha
        vistos.setdefault(k, []).append(d); out.append(f)
    return out

def _conocidos_registrados():
    """(liga, local, visita) -> fechas de partidos que ya estaban en el registro de consejos con fecha anterior a hoy."""
    import json as _j
    out = {}
    try:
        db = _j.load(open(BOLETOS_CFG["ruta"], encoding="utf-8"))
        hoy = pd.Timestamp.now(tz="UTC").tz_localize(None).normalize()
        for c in db.get("consejos", []):
            p = str(c.get("match_id", "")).split("_", 3)
            if len(p) == 4 and pd.Timestamp(c["fecha"]) < hoy:
                out.setdefault((p[0], p[2], p[3]), set()).add(pd.Timestamp(c["fecha"]))
    except Exception:
        return {}
    return {k: list(v) for k, v in out.items()}


FD_COMP = {"E0": "PL", "E1": "ELC", "SP1": "PD", "D1": "BL1", "I1": "SA", "F1": "FL1", "N1": "DED", "P1": "PPL"}

def completar_historico(history: pd.DataFrame, dias=25, codes=None) -> pd.DataFrame:
    """football-data.co.uk sube los resultados con 2-5 días de retraso (y openfootball, semanas). football-data.org (tu API_KEY_FD) sí trae los marcadores de ayer:
    se agregan los partidos ya jugados que el histórico todavía no tiene (solo goles; corners/tarjetas llegan cuando football-data.co.uk los publique).
    Así 'últimos 5 partidos', la forma y el modelo incluyen lo más reciente."""
    if not API_KEY_FD:
        print(" 🕒 Sin API_KEY_FD: no se completan resultados recientes"); return history
    codes = codes or list(FDUK_LEAGUES); hoy = pd.Timestamp.now().normalize(); desde = hoy - pd.Timedelta(days=dias)
    tz = getattr(history["date"].dt, "tz", None); nuevas = []
    for code in codes:
        comp = FD_COMP.get(code)
        if not comp:
            continue
        data = _fd_get(f"https://api.football-data.org/v4/competitions/{comp}/matches",
                       params={"status": "FINISHED", "dateFrom": desde.strftime("%Y-%m-%d"), "dateTo": (hoy + pd.Timedelta(days=1)).strftime("%Y-%m-%d")})
        ms = (data or {}).get("matches", [])
        if not ms:
            continue
        hl = history[history["league_code"] == code]
        known = hl[["home", "away"]].stack().unique()
        mapa = _map_league({m[k]["name"] for m in ms for k in ("homeTeam", "awayTeam")}, known)
        jug = {}
        for (h, a), g in hl.groupby(["home", "away"])["date"]:
            jug[(h, a)] = [pd.Timestamp(x).tz_localize(None) if getattr(x, "tzinfo", None) else pd.Timestamp(x) for x in g]
        for m in ms:
            sc = (m.get("score") or {}).get("fullTime") or {}
            if sc.get("home") is None or sc.get("away") is None:
                continue
            d = pd.to_datetime(m["utcDate"], utc=True).tz_localize(None).normalize()
            h, a = mapa.get(m["homeTeam"]["name"]), mapa.get(m["awayTeam"]["name"])
            if h is None or a is None or any(abs((d - x.normalize()).days) <= 3 for x in jug.get((h, a), [])):
                continue
            nuevas.append({"date": d.tz_localize("UTC") if tz is not None else d, "home": h, "away": a, "goals_h": int(sc["home"]), "goals_a": int(sc["away"]),
                           "league_code": code, "league": FDUK_LEAGUES.get(code, code), "season": history["season"].iloc[-1] if "season" in history else None,
                           "match_id": f"{code}_{d.strftime('%Y%m%d')}_{h}_{a}"})
    if not nuevas:
        print(" 🕒 Histórico al día (sin resultados recientes por completar)"); return history
    out = pd.concat([history, pd.DataFrame(nuevas)], ignore_index=True).sort_values("date").reset_index(drop=True)
    print(f" 🕒 {len(nuevas)} resultados recientes completados desde football-data.org (football-data.co.uk aún no los publica)")
    return out

def corregir_fechas_con_fd(fixtures: list, history: pd.DataFrame, dias=14) -> list:
    """football-data.org (tu API_KEY_FD) trae el calendario OFICIAL con fecha y hora: si el mismo local-visitante aparece en fixtures.csv u openfootball
    con otra fecha, manda la de football-data.org (los calendarios de respaldo suelen traer fechas viejas o sin reprogramar). Sin API_KEY_FD no hace nada."""
    if not API_KEY_FD or not fixtures:
        return fixtures
    hoy = pd.Timestamp.now().normalize(); n = 0
    for code in sorted({f["league_code"] for f in fixtures}):
        comp = FD_COMP.get(code)
        if not comp:
            continue
        data = _fd_get(f"https://api.football-data.org/v4/competitions/{comp}/matches",
                       params={"status": "SCHEDULED,TIMED,POSTPONED", "dateFrom": (hoy - pd.Timedelta(days=1)).strftime("%Y-%m-%d"), "dateTo": (hoy + pd.Timedelta(days=dias)).strftime("%Y-%m-%d")})
        ms = (data or {}).get("matches", [])
        if not ms:
            continue
        known = history.loc[history["league_code"] == code, ["home", "away"]].stack().unique()
        mapa = _map_league({m[k]["name"] for m in ms for k in ("homeTeam", "awayTeam")}, known)
        oficial = {}
        for m in ms:
            h, a = mapa.get(m["homeTeam"]["name"]), mapa.get(m["awayTeam"]["name"])
            if h and a and m.get("utcDate") and m.get("status") != "POSTPONED":
                oficial[(h, a)] = pd.to_datetime(m["utcDate"], utc=True)
        for f in fixtures:
            if f["league_code"] != code or (f["home"], f["away"]) not in oficial:
                continue
            d = oficial[(f["home"], f["away"])]; nd = d.strftime("%Y-%m-%d")
            if nd != f["date"]:
                print(f"  📅 {f['home']} vs {f['away']}: fecha {f['date']} → {nd} (calendario oficial de football-data.org)")
                f["date"] = nd; f["time"] = d.strftime("%H:%M"); f["match_id"] = f"{code}_{d.strftime('%Y%m%d')}_{f['home']}_{f['away']}"; n += 1
    if n:
        print(f" 📅 {n} fechas corregidas con el calendario oficial")
    return fixtures

def fetch_fixtures_completos(history: pd.DataFrame, codes=None) -> list:
    """fixtures.csv (con cuotas) + calendario de respaldo (sin cuotas) para lo que falte. Sin duplicados ni partidos ya jugados."""
    base = fetch_fduk_fixtures(codes)
    resp = fetch_fixtures_respaldo(history, codes)
    allf = sorted(base + resp, key=lambda f: (f["date"], f["time"], f["league_code"]))
    try:
        allf = corregir_fechas_con_fd(allf, history)
    except Exception as e:
        print(f"  ⚠️ no se pudieron verificar fechas con football-data.org: {e}")
    n0 = len(allf); allf = _depurar_fixtures(allf, history, conocidos=_conocidos_registrados())
    allf = sorted(allf, key=lambda f: (f["date"], f["time"], f["league_code"]))
    print(f" 📅 {len(base)} partidos con cuotas (football-data) + {len(resp)} del calendario de respaldo → {len(allf)} únicos ({n0 - len(allf)} duplicados o ya jugados descartados)")
    return allf

print("✅ Calendario de respaldo listo")
