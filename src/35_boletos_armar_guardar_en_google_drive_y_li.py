# ══════════════════════════════════════════════════════════════════════════
# CELDA 46 — BOLETOS: armar, guardar en Google Drive y liquidar línea por línea
# ══════════════════════════════════════════════════════════════════════════
import unicodedata as _ud

BOLETOS_CFG = {"ruta": "/content/drive/MyDrive/tipster/boletos.json"}

def montar_drive(ruta=None):
    """Monta Google Drive para que el historial NO se borre al cerrar Colab. Si no estás en Colab usa una carpeta local."""
    if ruta:
        BOLETOS_CFG["ruta"] = ruta
    try:
        from google.colab import drive
        drive.mount("/content/drive")
        os.makedirs(os.path.dirname(BOLETOS_CFG["ruta"]), exist_ok=True)
        print(f"✅ Drive montado. Tus boletos se guardan en: {BOLETOS_CFG['ruta']}")
    except Exception:
        BOLETOS_CFG["ruta"] = ruta or "boletos.json"
        print(f"⚠️ No estoy en Colab (o Drive no se pudo montar): guardo en {BOLETOS_CFG['ruta']}. En Colab esto se pierde al cerrar la sesión.")

def _cargar():
    p = BOLETOS_CFG["ruta"]
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    return {"siguiente_id": 1, "boletos": []}

def _guardar(db):
    p = BOLETOS_CFG["ruta"]
    os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=1, default=lambda o: float(o) if isinstance(o, (np.floating, np.integer)) else str(o))
    os.replace(tmp, p)                                   # escritura atómica: nunca queda el archivo a medias

def _n(s):
    return "".join(c for c in _ud.normalize("NFKD", str(s).lower()) if not _ud.combining(c))

# ── Lectura de líneas escritas a mano ────────────────────────────────────────
_STATS = {"corners": "corners", "corner": "corners", "tarjetas": "tarjetas", "tarjeta": "tarjetas", "sot": "sot", "puerta": "sot",
          "tiros": "tiros", "remates": "tiros", "faltas": "faltas", "goles": "goles", "gol": "goles"}
_RESULT = {"1": "1", "x": "X", "2": "2", "1x": "1X", "x2": "X2", "12": "12", "dnb1": "DNB1", "dnb2": "DNB2"}
_RE_LINEA = re.compile(r"^(?:(local|visita|visitante)\s+)?(?:(corners?|tarjetas?|sot|puerta|tiros|remates|faltas|goles?)\s+)?([ou])\s*(\d+(?:[.,]\d+)?)$")

def _leer_base(txt: str) -> dict:
    """
    '1' '2' 'x' '1x' 'x2' '12' 'dnb1' 'dnb2' · 'btts' 'nobtts' · 'o2.5' 'u2.5' (goles totales)
    'corners o9.5' 'tarjetas u4.5' 'sot o8.5' 'tiros o24.5' 'faltas o24.5' · por equipo: 'local sot o3.5' 'visita corners o4.5' 'local o1.5'
    """
    t = _n(txt).strip().replace("más de", "o").replace("mas de", "o").replace("menos de", "u").replace("over", "o").replace("under", "u")
    t = re.sub(r"\s+", " ", t)
    if t in _RESULT:
        return {"tipo": "resultado", "res": _RESULT[t]}
    if t in ("btts", "ambos", "ambos marcan"):
        return {"tipo": "btts", "si": True}
    if t in ("nobtts", "no btts", "ambos no marcan"):
        return {"tipo": "btts", "si": False}
    m = _RE_LINEA.match(t)
    if not m:
        raise ValueError(f"No entiendo la línea '{txt}'. Ejemplos: '1', 'x2', 'btts', 'o2.5', 'corners o9.5', 'tarjetas u4.5', 'local sot o3.5'")
    ambito, stat, op, linea = m.groups()
    return {"tipo": "total", "stat": _STATS.get(stat or "goles", "goles"), "ambito": {"local": "local", "visita": "visita", "visitante": "visita"}.get(ambito, "total"),
            "op": "over" if op == "o" else "under", "linea": float(linea.replace(",", "."))}

_RE_AH = re.compile(r"^ah\s+(local|visita|visitante)\s*([+-]?\d+(?:[.,]\d+)?)$")

def leer_linea(txt: str) -> dict:
    """Además de lo de _leer_base: 'ah local -1.5' · 'ah visita +0.5' · y el prefijo '1t ' para el primer tiempo ('1t o1.5', '1t 1', '1t btts', '1t ah local -0.5')."""
    t = _n(txt).strip(); t = re.sub(r"\s+", " ", t); tiempo = None
    if t.startswith("1t "):
        tiempo, t = "1T", t[3:].strip()
    m = _RE_AH.match(t)
    if m:
        spec = {"tipo": "ah", "lado": "local" if m.group(1) == "local" else "visita", "linea": float(m.group(2).replace(",", "."))}
        if round(spec["linea"] * 4) % 2:
            raise ValueError("En boletos usa líneas enteras o de medio punto (-1, -0.5, 0, +0.5…). Las de cuarto (±0.25) son medias apuestas y no se liquidan aquí.")
    else:
        spec = _leer_base(t)
    if tiempo:
        if spec["tipo"] == "total" and (spec["stat"] != "goles" or spec["ambito"] != "total"):
            raise ValueError("En el 1T solo se pueden liquidar goles totales, resultado, ambos marcan y hándicap (football-data no trae corners/tarjetas por mitad).")
        spec["tiempo"] = "1T"
    return spec

def describir(spec: dict, local: str, visita: str) -> str:
    p = "1T · " if spec.get("tiempo") == "1T" else ""
    return p + _describir_base(spec, local, visita)

def _describir_base(spec: dict, local: str, visita: str) -> str:
    if spec["tipo"] == "ah":
        eq = local if spec["lado"] == "local" else visita
        return f"{eq} {spec['linea']:+g} (hándicap asiático)"
    if spec["tipo"] == "resultado":
        return {"1": f"Gana {local}", "X": "Empate", "2": f"Gana {visita}", "1X": f"{local} o empate", "X2": f"{visita} o empate", "12": "Cualquiera gana (no empate)",
                "DNB1": f"{local} (empate no apuesta)", "DNB2": f"{visita} (empate no apuesta)"}[spec["res"]]
    if spec["tipo"] == "btts":
        return "Ambos marcan" if spec["si"] else "Ambos NO marcan"
    nom = {"goles": "goles", "corners": "corners", "tarjetas": "tarjetas", "sot": "tiros a puerta", "tiros": "tiros", "faltas": "faltas"}[spec["stat"]]
    quien = {"total": "", "local": f"{local}: ", "visita": f"{visita}: "}[spec["ambito"]]
    return f"{quien}{'Más' if spec['op'] == 'over' else 'Menos'} de {spec['linea']:g} {nom}"

# ── Probabilidad del modelo para esa línea (si se puede) ─────────────────────
def _poisson_over(mu, linea):
    from scipy.stats import poisson
    return float(1 - poisson.cdf(np.floor(linea), mu))

def prob_modelo_linea(spec: dict, mm: dict):
    if not mm:
        return None
    if spec["tipo"] == "ah":
        h = spec["linea"] if spec["lado"] == "local" else -spec["linea"]
        tabla = (mm.get("ht", {}) if spec.get("tiempo") == "1T" else mm).get("ah") or []
        for f in tabla:
            if abs(f["h"] - h) < 1e-9:
                return f["pw"] if spec["lado"] == "local" else f["pl"]
        return None
    if spec.get("tiempo") == "1T":
        p = (mm.get("ht") or {}).get("prob")
        if not p:
            return None
        if spec["tipo"] == "resultado":
            k = {"1": "local", "X": "empate", "2": "visitante", "1X": "x1", "X2": "x2", "12": "d12"}.get(spec["res"])
            return p.get(k) if k else None
        if spec["tipo"] == "btts":
            return p.get("btts") if spec["si"] else 1 - p["btts"]
        k = {0.5: "o05", 1.5: "o15", 2.5: "o25"}.get(spec["linea"])
        if k is None:
            return None
        return p[k] if spec["op"] == "over" else 1 - p[k]
    p = mm.get("prob", {})
    if spec["tipo"] == "resultado":
        k = {"1": "local", "X": "empate", "2": "visitante", "1X": "x1", "X2": "x2", "12": "d12", "DNB1": "dnb_l", "DNB2": "dnb_v"}[spec["res"]]
        return p.get(k)
    if spec["tipo"] == "btts":
        return p.get("btts") if spec["si"] else (None if p.get("btts") is None else 1 - p["btts"])
    s, amb, L = spec["stat"], spec["ambito"], spec["linea"]
    if s == "goles":
        mu = {"total": mm["lambda_local"] + mm["lambda_visit"], "local": mm["lambda_local"], "visita": mm["lambda_visit"]}[amb]
        if amb == "total":
            lh, la = np.array([mm["lambda_local"]]), np.array([mm["lambda_visit"]])
            M = score_matrices(lh, la, -0.03)[0]
            tot = np.add.outer(np.arange(M.shape[0]), np.arange(M.shape[1]))
            po = float(M[tot > L].sum())
        else:
            po = _poisson_over(mu, L)
        return po if spec["op"] == "over" else 1 - po
    s = {"tarjetas": "cards", "tiros": "shots", "faltas": "fouls"}.get(s, s)
    o = (mm.get("perfil") or {}).get(s)
    if not o:
        return None
    k = PERFIL_CFG["disp"][s]
    mu = {"total": o["esperado_total"], "local": o["esperado_local"], "visita": o["esperado_visit"]}[amb]
    po = _p_over(mu, k if amb == "total" else k / 2.0, L)
    return po if spec["op"] == "over" else 1 - po

# ── Evaluación contra el resultado real ──────────────────────────────────────
_COLS = {"corners": ("HC", "AC"), "sot": ("HST", "AST"), "tiros": ("HS", "AS"), "faltas": ("HF", "AF")}

def _valores(stat, r):
    """(local, visita) reales de esa estadística en la fila r del histórico; None si falta el dato."""
    if stat == "goles":
        a, b = r.get("goles_h"), r.get("goles_a")
    elif stat == "tarjetas":
        a = r.get("HY", np.nan) + r.get("HR", np.nan); b = r.get("AY", np.nan) + r.get("AR", np.nan)
    else:
        a, b = r.get(_COLS[stat][0], np.nan), r.get(_COLS[stat][1], np.nan)
    if a is None or b is None or pd.isna(a) or pd.isna(b):
        return None
    return float(a), float(b)

def evaluar_linea(spec: dict, r: dict):
    """1 = cumplida, 0 = fallada, 2 = anulada (empate no apuesta con empate), None = falta el dato (pendiente)."""
    if spec.get("tiempo") == "1T":
        a, b = r.get("HTHG"), r.get("HTAG")
        if a is None or b is None or pd.isna(a) or pd.isna(b):
            return None, "(esperando marcador al descanso)"
        r = dict(r, goles_h=a, goles_a=b)
    gh, ga = r.get("goles_h"), r.get("goles_a")
    if gh is None or ga is None or pd.isna(gh) or pd.isna(ga):
        return None, ""
    gh, ga = int(gh), int(ga); marcador = f"{gh}-{ga}"
    if spec["tipo"] == "ah":
        d = (gh - ga) if spec["lado"] == "local" else (ga - gh); v = d + spec["linea"]
        return (2 if abs(v) < 1e-9 else int(v > 0)), marcador
    if spec["tipo"] == "resultado":
        res = "1" if gh > ga else ("X" if gh == ga else "2"); k = spec["res"]
        if k in ("DNB1", "DNB2"):
            if res == "X":
                return 2, marcador
            return int((k == "DNB1") == (res == "1")), marcador
        return int(res in {"1": {"1"}, "X": {"X"}, "2": {"2"}, "1X": {"1", "X"}, "X2": {"X", "2"}, "12": {"1", "2"}}[k]), marcador
    if spec["tipo"] == "btts":
        v = gh > 0 and ga > 0
        return int(v == spec["si"]), marcador
    v = _valores(spec["stat"], r)
    if v is None:
        return None, marcador + " (esperando estadísticas)"
    val = {"total": v[0] + v[1], "local": v[0], "visita": v[1]}[spec["ambito"]]
    if val == spec["linea"]:
        return 2, f"{marcador} · {val:g}"
    ok = (val > spec["linea"]) if spec["op"] == "over" else (val < spec["linea"])
    return int(ok), f"{marcador} · {val:g}"

print("✅ Boletos: lectura, probabilidades y evaluación listos")
