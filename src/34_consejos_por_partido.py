# ══════════════════════════════════════════════════════════════════════════
# CELDA 45 — CONSEJOS POR PARTIDO (escenarios probables y consistentes + cuota mínima)
# ══════════════════════════════════════════════════════════════════════════
_STAT_SPEC = {"cards": "tarjetas", "shots": "tiros", "fouls": "faltas"}      # nombre en el perfil -> nombre en la línea (como lo evalúa el registro)
CONSEJO_CFG = {"p_min": 0.60, "fair_min": 1.20, "buffer": 0.04, "max_por_partido": 4, "max_por_familia": 2, "n_min_sede": 6}

def _hits(vals, line, over=True):
    v = [x for x in vals if x is not None]
    if not v:
        return None, 0
    return sum((x > line) == over for x in v), len(v)

def _consejo(mercado, familia, p, por_que, hr=None, n_ok=True, conf_ok=True, spec=None):
    """Nivel: Alta = probabilidad ≥68%, el historial reciente va en el mismo sentido y hay muestra; Media = ≥60% con una de las dos."""
    if p < CONSEJO_CFG["p_min"] or 1.0 / p < CONSEJO_CFG["fair_min"]:
        return None
    acuerdo = hr is not None and ((hr >= 0.5) == (p >= 0.5)) and abs(hr - p) <= 0.20
    if p >= 0.68 and acuerdo and n_ok and conf_ok:
        nivel = "Alta"
    elif p >= 0.60 and (acuerdo or (n_ok and conf_ok)) and (hr is None or acuerdo or hr >= 0.45):
        nivel = "Media"
    else:
        return None
    pm = max(0.05, p - CONSEJO_CFG["buffer"])
    return {"mercado": mercado, "familia": familia, "prob": round(p, 3), "cuota_justa": round(1 / p, 2), "cuota_min": round(1 / pm, 2),
            "nivel": nivel, "por_que": por_que, "spec": spec}

_FAM_PERFIL = ("corner", "tarjeta", "remate", "tiro", "falta", "puerta")


def _marcar_origen(res: list, mm: dict) -> list:
    """Etiqueta de dónde sale cada probabilidad (solo informativa, no cambia ningún número):
    'M' = cuota de mercado sin margen (el modelo propio pesa pool_a, hoy 0 %) · 'P' = modelo propio (perfil por sede, sin cuotas)."""
    pa = (globals().get("V4") or {}).get("pool_a", 0.0)
    for x in res:
        fam = (x.get("familia") or "").lower()
        if any(k in fam for k in _FAM_PERFIL):
            x["fp"] = "P"; x["prob_origen"] = "modelo propio (sin cuotas)"
        elif mm.get("mercado_usado") and pa < 1:
            x["fp"] = "M"; x["prob_origen"] = f"mercado sin margen (modelo propio pesa {pa*100:.0f}%)"
        else:
            x["fp"] = "P"; x["prob_origen"] = "modelo propio (sin cuotas)"
        x["explicacion"] = {k: v for k, v in {"goles_esp_local": mm.get("lambda_local"), "goles_esp_visita": mm.get("lambda_visit"), "confianza_modelo": mm.get("confianza"),
                            "margen_casas_pct": mm.get("margen_1x2_pct"), "origen": x["prob_origen"]}.items() if v is not None}
        if mm.get("prob_modelo_puro") is not None and x["fp"] == "M":
            x["prob_modelo_puro"] = mm["prob_modelo_puro"]
    return res


def consejos_partido(mm: dict, perfil: dict) -> list:
    """
    Arma las ideas del partido a partir de lo que ya calculó el modelo y del perfil por sede. NO hay cuotas reales para casi
    ninguno de estos mercados: se entrega la cuota justa y una cuota mínima (justa con 4 puntos de margen por error del modelo).
    Solo vale la pena si tu casa paga esa cuota mínima o más.
    """
    p = mm["prob"]; tl = (mm.get("tendencias") or {}).get("local", {}); tv = (mm.get("tendencias") or {}).get("visitante", {})
    conf_ok = (mm.get("confianza") or 0) >= 60
    loc, vis = mm["local"], mm["visitante"]; c = []
    def add(x):
        if x: c.append(x)
    # Resultado
    _RES = {"local": "1", "visitante": "2", "x1": "1X", "x2": "X2", "dnb_l": "DNB1", "dnb_v": "DNB2"}
    for k, nombre in (("local", f"Gana {loc}"), ("visitante", f"Gana {vis}"), ("x1", f"{loc} o empate"), ("x2", f"{vis} o empate"),
                      ("dnb_l", f"{loc} (empate no apuesta)"), ("dnb_v", f"{vis} (empate no apuesta)")):
        v = p.get(k)
        if v is None: continue
        hr = (tl.get("win", None) if k in ("local", "dnb_l") else tv.get("win", None) if k in ("visitante", "dnb_v") else None)
        hr = None if hr is None else hr / 100.0
        add(_consejo(nombre, "Resultado", v, [f"Modelo {v*100:.0f}%" + (f"; ganó {hr*100:.0f}% de sus últimos 10" if hr is not None else "")], hr, True, conf_ok,
                     {"tipo": "resultado", "res": _RES[k]}))
    # Goles
    ov = lambda k: [x / 100.0 for x in (tl.get(k), tv.get(k)) if x is not None]
    for key, nombre, tk, over in (("o15", "Más de 1.5 goles", "over15", True), ("o25", "Más de 2.5 goles", "over25", True), ("o35", "Más de 3.5 goles", "over35", True),
                                  ("u25", "Menos de 2.5 goles", "over25", False), ("btts", "Ambos marcan", "btts", True)):
        v = p.get(key)
        if v is None: continue
        h = ov(tk); hr = None if not h else (np.mean(h) if over else 1 - np.mean(h))
        add(_consejo(nombre, "Goles", v, [f"Modelo {v*100:.0f}%" + (f"; en los últimos 10 de cada uno: {np.mean(h)*100:.0f}% de media" if h else "")], hr, True, conf_ok,
                     {"tipo": "btts", "si": True} if key == "btts" else {"tipo": "total", "stat": "goles", "ambito": "total", "op": "over" if over else "under", "linea": {"o15": 1.5, "o25": 2.5, "o35": 3.5, "u25": 2.5}[key]}))
    v = p.get("btts")
    if v is not None:
        h = ov("btts"); hr = None if not h else 1 - np.mean(h)
        add(_consejo("Ambos NO marcan", "Goles", 1 - v, [f"Modelo {(1-v)*100:.0f}%"], hr, True, conf_ok, {"tipo": "btts", "si": False}))
    # Tiros, corners, tarjetas por sede
    ns_min = CONSEJO_CFG["n_min_sede"]
    for s, o in (perfil or {}).items():
        a, b = o["local_casa"], o["visita_fuera"]; n_ok = min(a.get("n", 0), b.get("n", 0)) >= ns_min
        for L, pv in o["lineas"].items():
            L = float(L)
            for over, pp in ((True, pv), (False, 1 - pv)):
                ha, na = _hits(a.get("ult_total", []), L, over); hb, nb = _hits(b.get("ult_total", []), L, over)
                hr = None if not (na and nb) else (ha / na + hb / nb) / 2
                txt = [f"Modelo {pp*100:.0f}% (esperado total {o['esperado_total']:.1f})"]
                if na and nb:
                    txt.append(f"en sus últimos {na} partidos en esa sede: {loc} {ha}/{na}, {vis} {hb}/{nb}")
                add(_consejo(f"{o['nombre']}: {'más' if over else 'menos'} de {L:g} (total)", o["nombre"], pp, txt, hr, n_ok, True,
                             {"tipo": "total", "stat": _STAT_SPEC.get(s, s), "ambito": "total", "op": "over" if over else "under", "linea": L}))
        if "lineas_local" in o:
            for lado, nombre_eq, key_l, det, vals in (("local", loc, "lineas_local", a, a.get("ult_favor", [])), ("visita", vis, "lineas_visit", b, b.get("ult_favor", []))):
                for L, pv in o[key_l].items():
                    L = float(L); h_, n_ = _hits(vals, L, True)
                    hr = None if not n_ else h_ / n_
                    add(_consejo(f"{nombre_eq}: más de {L:g} {o['nombre'].lower()}", o["nombre"], pv,
                                 [f"Modelo {pv*100:.0f}%" + (f"; {nombre_eq} lo superó {h_}/{n_} veces en esa sede" if n_ else "")], hr, n_ok, True,
                                 {"tipo": "total", "stat": _STAT_SPEC.get(s, s), "ambito": lado, "op": "over", "linea": L}))
    # Valor de precio (solo donde sí hay cuotas reales: 1X2 y Over/Under 2.5)
    for b in mm.get("apuestas", []):
        if b.get("valor"):
            c.append({"mercado": b["mercado"], "familia": "Valor de precio", "prob": b["prob_modelo"], "cuota_justa": round(1 / b["prob_justa"], 2) if b.get("prob_justa") else None,
                      "cuota_min": b["cuota"], "nivel": "Valor", "spec": {"1X2 Local": {"tipo": "resultado", "res": "1"}, "1X2 Empate": {"tipo": "resultado", "res": "X"}, "1X2 Visitante": {"tipo": "resultado", "res": "2"},
                      "Over 2.5": {"tipo": "total", "stat": "goles", "ambito": "total", "op": "over", "linea": 2.5},
                      "Under 2.5": {"tipo": "total", "stat": "goles", "ambito": "total", "op": "under", "linea": 2.5}}.get(b["mercado"]), "por_que": [f"Mejor cuota {b['cuota']} vs justa {round(1/b['prob_justa'],2) if b.get('prob_justa') else '—'}: pagan {b['ev_pct']:.1f}% más de lo justo (comparando precios, no es una predicción mejor)"]})
    # una sola línea por mercado y sentido: la que deja una cuota justa más cercana a 1.50 (las líneas lejanas pagan casi nada)
    mejores = {}
    for x in c:
        if x["nivel"] == "Valor":
            continue
        clave = (x["familia"], re.sub(r"\d+(\.\d+)?", "#", x["mercado"]))
        if clave not in mejores or abs(x["cuota_justa"] - 1.5) < abs(mejores[clave]["cuota_justa"] - 1.5):
            mejores[clave] = x
    c = [x for x in c if x["nivel"] == "Valor"] + list(mejores.values())
    orden = {"Valor": 0, "Alta": 1, "Media": 2}
    c.sort(key=lambda x: (orden[x["nivel"]], -x["prob"]))
    res, fam = [], {}
    for x in c:
        if fam.get(x["familia"], 0) >= CONSEJO_CFG["max_por_familia"] and x["nivel"] != "Valor":
            continue
        # evita ideas redundantes de la misma familia con probabilidad casi igual
        if any(r["familia"] == x["familia"] and r["mercado"].split(":")[0] == x["mercado"].split(":")[0] and abs(r["prob"] - x["prob"]) < 0.0 for r in res):
            continue
        res.append(x); fam[x["familia"]] = fam.get(x["familia"], 0) + 1
        if len(res) >= CONSEJO_CFG["max_por_partido"]:
            break
    return _marcar_origen(res, mm)

def agregar_perfil_y_consejos(analisis: dict, history: pd.DataFrame) -> dict:
    """Añade a cada partido el perfil por sede y los consejos; y arma la lista global de consejos destacados."""
    idx = PerfilIndex(history); now = pd.Timestamp.now(tz="UTC"); inv = {v: k for k, v in FDUK_LEAGUES.items()}
    PERFIL_CACHE.clear(); n_p = 0
    for mm in analisis.get("matches", []):
        code = inv.get(mm["liga"]); perfil = {}
        if code:
            try:
                perfil = perfil_partido(history[history["league_code"] == code], idx, mm["local"], mm["visitante"], now, lg=code)
            except Exception as e:
                perfil = {}
        elif mm["liga"] in ("Champions League", "Europa League"):      # sin liga propia: perfil de cada equipo en su liga doméstica
            try:
                perfil = perfil_partido(history, idx, mm["local"], mm["visitante"], now, lg=None, cruzado=True)
                if perfil:
                    mm["nota"] = (mm.get("nota") or "") + " Corners, tarjetas y tiros: estimados con el perfil de cada equipo en su liga doméstica (menos fiable que en liga)."
            except Exception:
                perfil = {}
        mm["perfil"] = perfil; n_p += bool(perfil)
        mm["consejos"] = consejos_partido(mm, perfil)
        niv = [x["nivel"] for x in mm["consejos"]]
        mm["veredicto"] = ("Hay escenarios consistentes" if ("Alta" in niv or "Valor" in niv) else "Solo escenarios de confianza media" if niv else "Sin escenario claro: mejor pasar")
    dest = []
    for mm in analisis.get("matches", []):
        for x in mm.get("consejos", [])[:2]:
            if x["nivel"] in ("Alta", "Valor"):
                dest.append({**x, "partido": mm["partido"], "fecha": mm["fecha"], "hora": mm["hora"], "liga": mm["liga"], "local": mm["local"], "visitante": mm["visitante"]})
    dest.sort(key=lambda x: ({"Valor": 0, "Alta": 1}[x["nivel"]], -x["prob"]))
    analisis["consejos"] = dest[:40]
    print(f" 💡 Perfil para {n_p} partidos; {len(dest)} consejos destacados")
    return analisis

print("✅ Consejos listos")
