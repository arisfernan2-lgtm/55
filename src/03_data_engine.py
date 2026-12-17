# ══════════════════════════════════════════════════════════════════════════
# CELDA 3 — DATA ENGINE (fetch robusto + caché con TTL + timestamps)
# ══════════════════════════════════════════════════════════════════════════
CACHE: Dict[str, dict] = {}         # key -> {"data":..., "ts": datetime}
LAST_UPDATED: Dict[str, datetime] = {}  # fuente -> último fetch exitoso
HEADERS_FD = {"X-Auth-Token": API_KEY_FD}

def _cache_get(key: str, ttl_min: int):
    entry = CACHE.get(key)
    if not entry:
        return None
    if (datetime.now() - entry["ts"]).total_seconds() > ttl_min * 60:
        return None
    return entry["data"]

def _cache_set(key: str, data):
    CACHE[key] = {"data": data, "ts": datetime.now()}

def _fd_get(url: str, params: dict = None, retries: int = MAX_RETRIES) -> Optional[dict]:
    """football-data.org con reintentos, backoff exponencial y manejo separado de 429/4xx/5xx."""
    for attempt in range(retries):
        try:
            r = requests.get(url, headers=HEADERS_FD, params=params, timeout=20)
            if r.status_code == 200:
                LAST_UPDATED["football-data.org"] = datetime.now()
                return r.json()
            if r.status_code == 429:
                wait = 65
                print(f"  ⏳ Rate limit FD. Esperando {wait}s...")
                time.sleep(wait)
                continue
            if 500 <= r.status_code < 600:
                wait = BACKOFF_BASE_SEC * (attempt + 1)
                print(f"  ⚠️ FD [{r.status_code}], reintentando en {wait}s...")
                time.sleep(wait)
                continue
            print(f"  ⚠️ FD [{r.status_code}] — error de cliente, no se reintenta")
            return None
        except requests.RequestException as e:
            print(f"  ❌ FD excepción: {e}")
            time.sleep(BACKOFF_BASE_SEC * (attempt + 1))
    return None

def fetch_historical(league_id: str, force_refresh: bool = False) -> pd.DataFrame:
    key = f"hist_{league_id}"
    if not force_refresh:
        cached = _cache_get(key, CACHE_TTL_MIN["hist"])
        if cached is not None:
            return cached
    data = _fd_get(f"https://api.football-data.org/v4/competitions/{league_id}/matches",
                    params={"status": "FINISHED"})
    if not data or "matches" not in data:
        return pd.DataFrame()
    seen_ids = set()
    rows = []
    for m in data["matches"]:
        match_id = m.get("id")
        if match_id in seen_ids:
            continue  # dedupe
        sc = m.get("score", {}).get("fullTime", {})
        gh, ga = sc.get("home"), sc.get("away")
        if gh is None or ga is None:
            continue  # partido sin marcador válido (aplazado/incompleto)
        seen_ids.add(match_id)
        rows.append({
            "match_id": match_id, "date": m["utcDate"],
            "home": m["homeTeam"]["name"], "away": m["awayTeam"]["name"],
            "goals_h": int(gh), "goals_a": int(ga),
        })
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows)
    df["date"] = pd.to_datetime(df["date"], utc=True)
    df = df.sort_values("date").reset_index(drop=True)
    _cache_set(key, df)
    return df

def fetch_scheduled(league_id: str, force_refresh: bool = False) -> list:
    key = f"sched_{league_id}"
    if not force_refresh:
        cached = _cache_get(key, CACHE_TTL_MIN["sched"])
        if cached is not None:
            return cached
    date_from = datetime.now().strftime("%Y-%m-%d")
    date_to = (datetime.now() + timedelta(days=DAYS_AHEAD)).strftime("%Y-%m-%d")
    data = _fd_get(f"https://api.football-data.org/v4/competitions/{league_id}/matches",
                    params={"status": "SCHEDULED", "dateFrom": date_from, "dateTo": date_to})
    matches = []
    if data and "matches" in data:
        for m in data["matches"]:
            matches.append({
                "match_id": m.get("id"), "date": m["utcDate"][:10],
                "time": m["utcDate"][11:16] + " UTC",
                "home": m["homeTeam"]["name"], "away": m["awayTeam"]["name"],
                "league": league_id,
            })
    _cache_set(key, matches)
    return matches

def _fetch_odds_market_group(sport_key: str, markets: str) -> list:
    """Una sola familia de mercados por llamada — si 'btts' no está disponible
    en tu plan, esto ya no tumba también h2h/totals (fix del error 422)."""
    try:
        r = requests.get(
            f"https://api.the-odds-api.com/v4/sports/{sport_key}/odds",
            params={"apiKey": API_KEY_ODDS, "regions": "eu", "markets": markets,
                     "oddsFormat": "decimal", "dateFormat": "iso"},
            timeout=15,
        )
        if r.status_code == 200:
            LAST_UPDATED["the-odds-api"] = datetime.now()
            return r.json()
        print(f"  ⚠️ Odds API [{r.status_code}] para mercados '{markets}' — se omite ese grupo")
        return []
    except Exception as e:
        print(f"  ❌ Odds API ({markets}): {e}")
        return []

def fetch_odds(sport_key: str, force_refresh: bool = False) -> list:
    """Combina h2h+totals (grupo A) y btts (grupo B) en llamadas separadas
    y las junta por partido, para que un mercado no disponible no elimine
    a los demás."""
    key = f"odds_{sport_key}"
    if not force_refresh:
        cached = _cache_get(key, CACHE_TTL_MIN["odds"])
        if cached is not None:
            return cached
    group_a = _fetch_odds_market_group(sport_key, "h2h,totals")
    group_b = _fetch_odds_market_group(sport_key, "btts")
    by_id = {g["id"]: g for g in group_a if "id" in g}
    for g in group_b:
        gid = g.get("id")
        if gid in by_id:
            by_id[gid]["bookmakers"] = by_id[gid].get("bookmakers", []) + g.get("bookmakers", [])
        elif gid:
            by_id[gid] = g
    merged = list(by_id.values())
    _cache_set(key, merged)
    return merged

def parse_all_odds(raw: list, home: str, away: str) -> Dict[str, List[float]]:
    """
    A diferencia del V1 (que solo guardaba la MEJOR cuota), aquí se guardan
    TODAS las cuotas por casa de apuestas y mercado, para poder calcular
    fair odds (quitando el margen) en el Value Engine.
    """
    # Se evalúan local y visitante en conjunto. Prioridad: exacto > aproximado. Si hay más de un evento plausible
    # (distinta hora de inicio) en el mejor nivel, es AMBIGUO y no se usan sus cuotas.
    exactos, aprox = [], []
    for g in raw:
        ok, f1 = teams_match(g.get("home_team", ""), home)
        ok2, f2 = teams_match(g.get("away_team", ""), away)
        if ok and ok2:
            (aprox if (f1 or f2) else exactos).append(g)
    cand, fuzzy = (exactos, False) if exactos else (aprox, True)
    if not cand:
        return {}
    if len({c.get("commence_time") for c in cand}) > 1:
        return {"_ambiguo": True}
    game = cand[0]
    home_api, away_api = game.get("home_team", ""), game.get("away_team", "")
    out: Dict[str, List[float]] = {}
    for bm in game.get("bookmakers", []):
        for mkt in bm.get("markets", []):
            k = mkt["key"]
            for o in mkt.get("outcomes", []):
                name = o["name"].lower().strip()
                try:
                    price = float(o.get("price"))
                except (TypeError, ValueError):
                    continue
                if not (1.01 <= price <= 1000):   # cuota nula, no numérica o fuera de rango: se descarta
                    continue
                point = o.get("point", None)
                if k == "h2h":
                    key_ = "1" if o["name"] == home_api else ("2" if o["name"] == away_api else "X" if "draw" in name else None)
                elif k == "totals" and point is not None:
                    key_ = f"{'over' if 'over' in name else 'under'}_{point}"
                elif k == "btts":
                    key_ = "btts_yes" if name in ("yes", "sí", "si") else ("btts_no" if name == "no" else None)
                else:
                    key_ = None
                if key_:
                    out.setdefault(key_, []).append(price)
    if fuzzy:
        out["_fuzzy_match"] = True
    out["_evento"] = {"id": game.get("id"), "inicio": game.get("commence_time"), "local_api": home_api, "visitante_api": away_api,
                      "actualizado": [bm.get("last_update") for bm in game.get("bookmakers", []) if bm.get("last_update")][:1]}
    return out

print("✅ Data Engine listo")
