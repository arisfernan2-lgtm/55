# ════════════════════════════════════════════════════════
# PICKS DE HOY — lista ya filtrada para el agente (Hermes/Telegram): data/picks_hoy.json
# Los criterios viven AQUÍ (no en el prompt del agente), así quedan auditados y versionados.
# ════════════════════════════════════════════════════════
PICKS_CFG = {"max": 3, "prob_min": 0.70, "niveles": ("Alta", "Valor"), "min_cerrados": 20, "ev_min": 3.0, "ev_max": 25.0, "excluir_ligas": ("Champions League", "Europa League"), "utc_madrugada": 5,
             "stake_base_pct": 2.0, "stake_max_pick_pct": 5.0, "tope_diario_pct": 6.0, "max_por_liga": 2}
_EV_NOMBRE = {("resultado", "1"): "1X2 Local", ("resultado", "X"): "1X2 Empate", ("resultado", "2"): "1X2 Visitante"}

def _ev_de(mm, x):
    t = x.get("spec") or {}
    n = _EV_NOMBRE.get((t.get("tipo"), t.get("res"))) or (("Over 2.5" if t.get("op") == "over" else "Under 2.5") if (t.get("tipo") == "total" and t.get("stat") == "goles" and t.get("ambito") == "total" and t.get("linea") == 2.5) else None)
    for a in mm.get("apuestas", []):
        if n and a.get("mercado") == n:
            return a
    return None

def asignar_stakes(sel):
    """Stake sugerido (% de banca) por pick, con tope por pick y tope diario acumulado: si la suma lo supera, se reescala proporcionalmente."""
    base = min(PICKS_CFG["stake_base_pct"], PICKS_CFG["stake_max_pick_pct"])
    tot = base * len(sel); f = min(1.0, PICKS_CFG["tope_diario_pct"] / tot) if tot else 1.0
    for p in sel:
        p["stake_pct"] = round(base * f, 2)
    return sel

def picks_de_hoy(analisis, ruta=None, ahora=None):
    import json as _j, os as _o
    ruta = ruta or BOLETOS_CFG["ruta"]; carpeta = _o.path.dirname(ruta) or "."
    cerr = {}
    if _o.path.exists(ruta):
        for c in _j.load(open(ruta, encoding="utf-8")).get("consejos", []):
            if c.get("resultado") in (0, 1):
                cerr[c["familia"]] = cerr.get(c["familia"], 0) + 1
    ahora = ahora or pd.Timestamp.now(tz="UTC"); hoy_col = (ahora - pd.Timedelta(hours=5)).strftime("%Y-%m-%d"); man = (ahora - pd.Timedelta(hours=5) + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    def es_hoy(m):
        if m["fecha"] == hoy_col:
            return True
        h = str(m.get("hora") or "")[:5]
        return m["fecha"] == man and len(h) == 5 and h[2] == ":" and int(h[:2]) < PICKS_CFG["utc_madrugada"]      # partidos de la noche en Colombia (ya es el día siguiente en UTC)
    cand, desc = [], {}
    def no(m):
        desc[m] = desc.get(m, 0) + 1
    for mm in analisis.get("matches", []):
        if not es_hoy(mm):
            continue
        if mm["liga"] in PICKS_CFG["excluir_ligas"]:
            no("Champions/Europa League excluidas"); continue
        mejor = None
        for x in mm.get("consejos", []):
            if x.get("nivel") not in PICKS_CFG["niveles"] or x.get("prob", 0) < PICKS_CFG["prob_min"]:
                no("prob o nivel insuficiente"); continue
            if cerr.get(x.get("familia"), 0) < PICKS_CFG["min_cerrados"] and x.get("nivel") != "Valor":
                no(f"menos de {PICKS_CFG['min_cerrados']} cerrados en ese mercado"); continue
            a = _ev_de(mm, x)
            if a is not None:
                ev = a.get("ev_pct")
                if ev is None or ev <= PICKS_CFG["ev_min"]:
                    no("EV bajo"); continue
                if ev > PICKS_CFG["ev_max"]:
                    no("EV sospechosamente alto"); continue
            if mejor is None or x["prob"] > mejor[0]["prob"]:
                mejor = (x, a)
        if mejor:
            x, a = mejor
            cand.append({"partido": mm["partido"], "liga": mm["liga"], "fecha": mm["fecha"], "hora_utc": mm.get("hora") or "", "mercado": x["mercado"], "familia": x.get("familia"), "nivel": x["nivel"],
                         "prob": round(x["prob"], 3), "cuota_min": x.get("cuota_min"), "cuota_justa": x.get("cuota_justa"),
                         "cuota_mercado": a.get("cuota") if a else None, "ev_pct": round(a["ev_pct"], 1) if a else None,
                         "tipo_cuota": "mercado real (con EV)" if a else "solo cuota mínima: compárala con tu casa"})
    cand.sort(key=lambda p: -p["prob"]); sel, por_liga = [], {}
    for p in cand:   # un pick por partido (ya) y máximo por liga: evita concentrar el riesgo
        if len(sel) >= PICKS_CFG["max"]:
            break
        if por_liga.get(p["liga"], 0) >= PICKS_CFG["max_por_liga"]:
            no("tope de picks por liga"); continue
        por_liga[p["liga"]] = por_liga.get(p["liga"], 0) + 1; sel.append(p)
    sel = asignar_stakes(sel)
    if sel:
        lin = []
        for p in sel:
            cu = f"cuota mercado {p['cuota_mercado']} · EV {p['ev_pct']:+.1f}%" if p["ev_pct"] is not None else f"cuota mínima {p['cuota_min']} (compárala con tu casa)"
            lin.append(f"• {p['partido']} ({p['liga']}{(' · ' + p['hora_utc'] + ' UTC') if p['hora_utc'] else ''})\n  {p['mercado']} · {p['prob']*100:.0f}% · {cu}")
        msg = "Picks de hoy:\n" + "\n".join(lin) + f"\nStake sugerido {sel[0]['stake_pct']}% de tu banca por pick (tope del día {PICKS_CFG['tope_diario_pct']}% en total). Es una probabilidad, no una garantía."
    else:
        msg = "Hoy no hay picks buenos. No apostar también es una decisión."
    out = {"generado": datetime.now().strftime("%Y-%m-%d %H:%M"), "fecha_colombia": hoy_col, "n_picks": len(sel), "picks": sel, "descartados": desc,
           "criterios": {k: (list(v) if isinstance(v, tuple) else v) for k, v in PICKS_CFG.items()}, "mensaje": msg}
    with open(_o.path.join(carpeta, "picks_hoy.json"), "w", encoding="utf-8") as f:
        _j.dump(out, f, ensure_ascii=False, indent=1)
    # Historial: cada pick recomendado se guarda UNA vez (por día, partido y mercado) para poder ver después si acertó
    rh = _o.path.join(carpeta, "picks_historial.json")
    H = _j.load(open(rh, encoding="utf-8")) if _o.path.exists(rh) else []
    vistos = {(h["dia"], h["partido"], h["mercado"]) for h in H}
    for p in sel:
        if (hoy_col, p["partido"], p["mercado"]) not in vistos:
            H.append({"dia": hoy_col, "partido": p["partido"], "liga": p["liga"], "fecha": p["fecha"], "mercado": p["mercado"], "familia": p.get("familia"),
                      "nivel": p["nivel"], "prob": p["prob"], "cuota_min": p.get("cuota_min"), "stake_pct": p.get("stake_pct")})
    with open(rh, "w", encoding="utf-8") as f:
        _j.dump(H, f, ensure_ascii=False, indent=1)
    print(f" 🎯 Picks de hoy: {len(sel)}")
    return out

print("✅ Picks de hoy listo")
