# ══════════════════════════════════════════════════════════════════════════
# CELDA 60 — CASAS DE APUESTAS + MOVIMIENTO DE CUOTAS
# ══════════════════════════════════════════════════════════════════════════
# 1) Compara lo que paga cada casa que publica football-data.co.uk (fixtures.csv) en 1X2 y Más/Menos 2.5, con su margen.
# 2) Guarda una "foto" de las cuotas en cada ejecución (odds_hist.json, junto a tus boletos) y calcula cómo se mueve el mercado.
# Nota: football-data no incluye casas colombianas (Wplay, Betplay…): usa "Mis cuotas" en el panel para compararlas con estas.
CASAS_1X2 = {"B365": "Bet365", "BW": "Bwin", "IW": "Interwetten", "PS": "Pinnacle", "WH": "William Hill", "VC": "VC Bet", "BF": "Betfair",
             "LB": "Ladbrokes", "SB": "Sportingbet", "GB": "Gamebookers", "SJ": "Stan James", "SO": "Sporting Odds", "BS": "Blue Square", "SY": "Stanleybet", "BFE": "Betfair Exchange"}
CASAS_OU = {"B365": ("B365>2.5", "B365<2.5"), "PS": ("P>2.5", "P<2.5"), "BFE": ("BFE>2.5", "BFE<2.5")}
ODDS_HIST_CFG = {"max_snaps": 40, "dias_purga": 10, "min_horas": 3.0}

def _ruta_odds_hist():
    return os.path.join(os.path.dirname(BOLETOS_CFG["ruta"]), "odds_hist.json")

def _casas_csv():
    txt = _cache_get("fduk_fixtures", 10 ** 7)
    if txt is None:
        fetch_fduk_fixtures()
        txt = _cache_get("fduk_fixtures", 10 ** 7)
    if txt is None:
        return pd.DataFrame()
    df = pd.read_csv(io.StringIO(txt), on_bad_lines="skip")
    df.columns = [str(c).replace("﻿", "").replace("ï»¿", "").strip() for c in df.columns]
    df = df.dropna(subset=["HomeTeam", "AwayTeam"]); df["_d"] = pd.to_datetime(df["Date"], dayfirst=True, errors="coerce"); df = df.dropna(subset=["_d"])
    df["_id"] = [f"{r['Div']}_{r['_d'].strftime('%Y%m%d')}_{r['HomeTeam']}_{r['AwayTeam']}" for _, r in df.iterrows()]
    return df.drop_duplicates("_id").set_index("_id")

def _v(r, c):
    x = pd.to_numeric(r.get(c), errors="coerce")
    return float(x) if pd.notna(x) and x > 1 else None

def _margen(o):
    return round((sum(1.0 / x for x in o) - 1.0) * 100, 1)

def _casas_de(r):
    x12, ou = [], []
    for p, n in CASAS_1X2.items():
        o = [_v(r, p + s) for s in "HDA"]
        if all(o):
            x12.append({"c": n, "o": [round(v, 2) for v in o], "mg": _margen(o)})
    for p, (a, b) in CASAS_OU.items():
        o = [_v(r, a), _v(r, b)]
        if all(o):
            ou.append({"c": CASAS_1X2.get(p, p), "o": [round(v, 2) for v in o], "mg": _margen(o)})
    ref = {}
    for nom, pre in (("avg", "Avg"), ("max", "Max")):
        o = [_v(r, pre + s) for s in "HDA"]; q = [_v(r, pre + ">2.5"), _v(r, pre + "<2.5")]
        ref[nom] = {"x12": [round(v, 2) for v in o] if all(o) else None, "ou": [round(v, 2) for v in q] if all(q) else None}
    return {"x12": x12, "ou": ou, **ref}

def _probs_sin_margen(o):
    if not o or not all(o):
        return None
    s = sum(1.0 / x for x in o)
    return [(1.0 / x) / s for x in o]

def agregar_casas(analisis, hist=None):
    df = _casas_csv()
    ruta = _ruta_odds_hist()
    try:
        H = json.load(open(ruta, encoding="utf-8"))
    except Exception:
        H = {}
    ahora = datetime.now()
    nc = nm = 0
    for m in analisis.get("matches", []):
        r = df.loc[m["id"]] if (len(df) and m["id"] in df.index) else None
        if r is not None:
            c = _casas_de(r)
        elif m["id"] in globals().get("APIF_CASAS", {}):     # ligas de API-Football (CELDA 61)
            c = APIF_CASAS[m["id"]]
        else:
            continue
        if not c["x12"] and not c["ou"] and not (c.get("avg") or {}).get("x12"):
            continue
        m["casas"] = c; nc += 1
        ps = next((x["o"] for x in c["x12"] if x["c"] == "Pinnacle"), None)
        snap = {"t": ahora.strftime("%Y-%m-%dT%H:%M"), "a": c["avg"]["x12"], "m": c["max"]["x12"], "ou": c["avg"]["ou"], "ps": ps}
        e = H.setdefault(m["id"], {"liga": m["liga"], "partido": m["partido"], "fecha": m["fecha"], "snaps": []})
        S = e["snaps"]
        if not S or S[-1]["a"] != snap["a"] or S[-1].get("ou") != snap["ou"] or S[-1].get("ps") != snap["ps"]:
            if not S or (ahora - datetime.fromisoformat(S[-1]["t"])).total_seconds() / 3600 >= ODDS_HIST_CFG["min_horas"] or S[-1]["a"] != snap["a"]:
                S.append(snap)
        e["snaps"] = S[-ODDS_HIST_CFG["max_snaps"]:]
        if len(e["snaps"]) >= 2:
            p0, p1 = _probs_sin_margen(e["snaps"][0]["a"]), _probs_sin_margen(e["snaps"][-1]["a"])
            q0, q1 = _probs_sin_margen(e["snaps"][0].get("ou")), _probs_sin_margen(e["snaps"][-1].get("ou"))
            horas = (datetime.fromisoformat(e["snaps"][-1]["t"]) - datetime.fromisoformat(e["snaps"][0]["t"])).total_seconds() / 3600
            m["mov"] = {"n": len(e["snaps"]), "horas": round(horas, 1), "snaps": [{"t": s["t"], "a": s["a"], "ou": s.get("ou"), "ps": s.get("ps")} for s in e["snaps"]],
                        "d1x2": [round((b - a) * 100, 2) for a, b in zip(p0, p1)] if p0 and p1 else None,
                        "dou": round((q1[0] - q0[0]) * 100, 2) if q0 and q1 else None}
            nm += 1
    lim = (ahora - pd.Timedelta(days=ODDS_HIST_CFG["dias_purga"])).strftime("%Y-%m-%d")
    H = {k: v for k, v in H.items() if v.get("fecha", "9") >= lim}
    try:
        os.makedirs(os.path.dirname(ruta), exist_ok=True); json.dump(H, open(ruta, "w", encoding="utf-8"), ensure_ascii=False)
    except Exception as ex:
        print(f"  ⚠ no pude guardar odds_hist.json: {ex}")
    print(f" 🏦 Casas: {nc} partidos con cuotas por casa · movimiento calculado en {nm} (historial: {len(H)} partidos)")
    return analisis

print("✅ Casas y movimiento listos")
