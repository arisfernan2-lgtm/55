# ══════════════════════════════════════════════════════════════════════════
# CELDA 15 — LOADER football-data.co.uk
# ══════════════════════════════════════════════════════════════════════════
import io, re

_NUM = ["FTHG", "FTAG", "HS", "AS", "HST", "AST", "HF", "AF", "HC", "AC",
        "HY", "AY", "HR", "AR", "HTHG", "HTAG"]
_ODDS_COLS = ["AvgH", "AvgD", "AvgA", "Avg>2.5", "Avg<2.5",
              "MaxH", "MaxD", "MaxA", "Max>2.5", "Max<2.5",
              "B365H", "B365D", "B365A", "B365>2.5", "B365<2.5",
              "AvgCH", "AvgCD", "AvgCA", "AvgC>2.5", "AvgC<2.5"]

def _parse_fduk_csv(text: str, league_code: str) -> pd.DataFrame:
    df = pd.read_csv(io.StringIO(text), on_bad_lines="skip")
    df.columns = [str(c).replace("\ufeff", "").replace("ï»¿", "").strip() for c in df.columns]
    df = df.dropna(subset=["HomeTeam", "AwayTeam"])
    if df.empty:
        return pd.DataFrame()
    df["date"] = pd.to_datetime(df["Date"], dayfirst=True, errors="coerce", utc=True)
    df = df.dropna(subset=["date"])
    for c in _NUM + _ODDS_COLS:
        if c not in df.columns:
            df[c] = np.nan
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["league_code"] = league_code
    df["league"] = FDUK_LEAGUES.get(league_code, league_code)
    return df

def fetch_fduk_history(codes=None, seasons=None, force_refresh=False) -> pd.DataFrame:
    """Histórico terminado con corners/tarjetas/tiros/cuotas. Columnas base
    compatibles con tu V2: match_id, date, home, away, goals_h, goals_a."""
    codes = codes or list(FDUK_LEAGUES)
    seasons = seasons or FDUK_SEASONS
    frames = []
    for code in codes:
        for s in seasons:
            key = f"fduk_{code}_{s}"
            ttl = CACHE_TTL_MIN["hist"] if s == seasons[0] else 7 * 24 * 60
            txt = None if force_refresh else _cache_get(key, ttl)
            if txt is None:
                try:
                    r = requests.get(f"{FDUK_BASE}/mmz4281/{s}/{code}.csv", timeout=25)
                    if r.status_code != 200:
                        print(f"  ⚠️ {code} {s}: HTTP {r.status_code}")
                        continue
                    txt = r.content.decode("utf-8-sig") # Usamos utf-8-sig para omitir BOM automáticamente
                    _cache_set(key, txt)
                    LAST_UPDATED["football-data.co.uk"] = datetime.now()
                except requests.RequestException as e:
                    print(f"  ❌ {code} {s}: {e}")
                    continue
            d = _parse_fduk_csv(txt, code)
            if not d.empty:
                d["season"] = s
                frames.append(d)
    if not frames:
        return pd.DataFrame()
    df = pd.concat(frames, ignore_index=True)
    df = df.dropna(subset=["FTHG", "FTAG"])
    df = df.rename(columns={"HomeTeam": "home", "AwayTeam": "away",
                            "FTHG": "goals_h", "FTAG": "goals_a"})
    df["goals_h"] = df["goals_h"].astype(int)
    df["goals_a"] = df["goals_a"].astype(int)

    # Aseguramos la limpieza de la columna Div en el histórico
    for col in df.columns:
        if "Div" in col:
            df = df.rename(columns={col: "Div"})

    df["match_id"] = (df["league_code"] + "_" + df["date"].dt.strftime("%Y%m%d")
                      + "_" + df["home"] + "_" + df["away"])
    df = df.drop_duplicates("match_id").sort_values("date").reset_index(drop=True)
    return df

def fetch_fduk_fixtures(codes=None) -> list:
    """Próximos partidos con cuotas de cierre/actuales (fixtures.csv). Los
    nombres de equipo son los MISMOS que en el histórico, así que no hay
    problema de emparejamiento como con The Odds API."""
    codes = codes or list(FDUK_LEAGUES)
    cached = _cache_get("fduk_fixtures", CACHE_TTL_MIN["sched"])
    if cached is None:
        try:
            r = requests.get(f"{FDUK_BASE}/fixtures.csv", timeout=25)
            if r.status_code != 200:
                print(f"  ⚠️ fixtures.csv: HTTP {r.status_code}")
                return []
            cached = r.content.decode("utf-8-sig") # Limpiamos BOM potencial aquí también
            _cache_set("fduk_fixtures", cached)
        except requests.RequestException as e:
            print(f"  ❌ fixtures.csv: {e}")
            return []
    df = pd.read_csv(io.StringIO(cached), on_bad_lines="skip")

    # Limpia SOLO el BOM/espacios del nombre de columna (NO quitar '>' ni '<': Avg>2.5 y Avg<2.5 se confundirían)
    df.columns = [str(c).replace("\ufeff", "").replace("ï»¿", "").strip() for c in df.columns]

    df = df.dropna(subset=["HomeTeam", "AwayTeam"])
    df["date"] = pd.to_datetime(df["Date"], dayfirst=True, errors="coerce")
    df = df.dropna(subset=["date"])
    df = df[df["Div"].isin(codes)]
    limit = pd.Timestamp.now().normalize() + pd.Timedelta(days=DAYS_AHEAD)
    df = df[(df["date"] >= pd.Timestamp.normalize(pd.Timestamp.now())) & (df["date"] <= limit)]
    out = []
    for _, r in df.iterrows():
        odds = {}
        def pick(*cols):
            for c in cols:
                v = pd.to_numeric(r.get(c), errors="coerce")
                if pd.notna(v) and v > 1:
                    return float(v)
            return None
        odds["1"] = pick("MaxH", "AvgH", "B365H"); odds["X"] = pick("MaxD", "AvgD", "B365D")
        odds["2"] = pick("MaxA", "AvgA", "B365A")
        odds["over_2.5"] = pick("Max>2.5", "Avg>2.5", "B365>2.5")
        odds["under_2.5"] = pick("Max<2.5", "Avg<2.5", "B365<2.5")
        avg = {"1": pick("AvgH", "B365H"), "X": pick("AvgD", "B365D"), "2": pick("AvgA", "B365A"),
               "over_2.5": pick("Avg>2.5", "B365>2.5"), "under_2.5": pick("Avg<2.5", "B365<2.5")}
        out.append({
            "match_id": f"{r['Div']}_{r['date'].strftime('%Y%m%d')}_{r['HomeTeam']}_{r['AwayTeam']}",
            "date": r["date"].strftime("%Y-%m-%d"),
            "time": str(r.get("Time", "")) if pd.notna(r.get("Time", np.nan)) else "",
            "home": r["HomeTeam"], "away": r["AwayTeam"], "league_code": r["Div"],
            "league": FDUK_LEAGUES.get(r["Div"], r["Div"]),
            "odds_best": {k: v for k, v in odds.items() if v},
            "odds_avg": {k: v for k, v in avg.items() if v},
        })
    return out

print("✅ Loader football-data.co.uk listo (BOM limpio, cuotas Over/Under conservadas)")
