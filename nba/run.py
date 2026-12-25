"""NBA v1: python nba/run.py [--datos nba/data] [--salida site/nba/index.html]. Sin claves: solo modelo. Con API_KEY_ODDS: máx. 1 consulta al día."""
import os, sys, json, argparse, datetime as dt, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import nba_core as N
import jugadores as J

def main(datos="nba/data", salida="site/nba/index.html", ahora=None, bajar=N.bajar_partidos, lesiones=N.bajar_lesiones, clave=None):
    ahora = ahora or dt.datetime.now(dt.timezone.utc); hoy = ahora.date(); D = lambda n: os.path.join(datos, n)
    P = {p["id"]: p for p in N.cargar_json(D("partidos.json"), [])}
    desde = (max((dt.datetime.fromisoformat(p["fecha"].replace("Z", "+00:00")).date() for p in P.values() if p["final"]), default=dt.date(2025, 10, 1)) - dt.timedelta(days=5)) if P else dt.date(2025, 10, 1)
    nuevos = bajar(desde, hoy + dt.timedelta(days=2), inicial=not P) if bajar is N.bajar_partidos else bajar(desde, hoy + dt.timedelta(days=2)); P.update(nuevos); partidos = sorted(P.values(), key=lambda p: p["fecha"])
    if not nuevos and not P: print("⚠️ ESPN no respondió y no hay caché"); return None
    N.guardar_json(D("partidos.json"), partidos)
    est, bt = N.construir_estado(partidos); back = N.evaluar_backtest(bt); les = lesiones() or N.cargar_json(D("lesiones.json"), {}); N.guardar_json(D("lesiones.json"), les)
    cu, estado_odds = N.cuotas_cache(clave if clave is not None else os.environ.get("API_KEY_ODDS", ""), D("odds_hoy.json"), ahora)
    res = {}
    for g in (cu or {}).get("partidos", []):
        try: r = N.resumen_cuotas(g); res[(r["local"], r["visita"])] = r
        except Exception: continue
    preds = N.cargar_json(D("predicciones.json"), {}); reg = N.cargar_json(D("registro.json"), [])
    fx = []; vistos = {r["id"] for r in reg} if False else {r["id"] for r in reg}
    for p in partidos:
        if p["final"]: continue
        ini = dt.datetime.fromisoformat(p["fecha"].replace("Z", "+00:00"))
        if not (ahora - dt.timedelta(hours=4) <= ini <= ahora + dt.timedelta(days=2)): continue
        pr = N.prediccion(est, p["local"], p["visita"], ini.date()); c = res.get((p["local"], p["visita"]))
        cands = N.candidatos(pr, c) if c else []; picks = N.elegir_picks(cands)
        if p["id"] not in preds and ini > ahora:
            preds[p["id"]] = {"p_modelo": round(pr["p_local"], 4), "p_mercado": round(c["ml"]["p_local"], 4) if c and "ml" in c else None, "guardado": ahora.isoformat()}
        elif p["id"] in preds and preds[p["id"]].get("p_mercado") is None and c and "ml" in c and ini > ahora: preds[p["id"]]["p_mercado"] = round(c["ml"]["p_local"], 4)
        fx.append({"id": p["id"], "inicio": p["fecha"], "local": p["local"], "visita": p["visita"], "p_local": round(pr["p_local"], 4), "margen": round(pr["margen"], 1), "total": round(pr["total"], 1),
                   "mercado": c, "candidatos": cands, "pick": picks[0] if picks else None, "futuro": ini > ahora,
                   "les_local": [x for x in les.get(p["local"], []) if x["estado"] == "Out"][:6], "les_visita": [x for x in les.get(p["visita"], []) if x["estado"] == "Out"][:6]})
    fx.sort(key=lambda f: f["inicio"])
    elegidos = sorted([f for f in fx if f["pick"] and f["futuro"]], key=lambda f: -f["pick"]["ev_pct"])[:N.CFG["max_picks"]]
    for f in elegidos:
        k = f"{f['id']}|{f['pick']['mercado']}|{f['pick']['seleccion']}"
        if k not in vistos:
            reg.append({"id": k, "game_id": f["id"], "dia": hoy.isoformat(), "inicio": f["inicio"], "partido": f"{f['local']} vs {f['visita']}", "local": f["local"], **{x: f["pick"][x] for x in ("mercado", "seleccion", "linea", "prob_modelo", "prob_mercado", "cuota", "ev_pct")},
                        "stake_pct": N.CFG["stake_pct"], "resultado": None})
    N.liquidar(reg, partidos); N.guardar_json(D("registro.json"), reg); N.guardar_json(D("predicciones.json"), preds)
    equipos = sorted([{"equipo": e, "elo": round(v), "of": round(est["of"].get(e, 0), 1), "de": round(est["de"].get(e, 0), 1), "n": est["n"].get(e, 0), "out": sum(1 for x in les.get(e, []) if x["estado"] == "Out")}
                      for e, v in est["elo"].items() if est["n"].get(e, 0) > 0], key=lambda x: -x["elo"])
    picks_hoy = {"generado": ahora.strftime("%Y-%m-%d %H:%M UTC"), "aviso": "Paper trading: el modelo NBA aún no demostró ventaja. Máx. 1% de banca por pick.", "picks": [{**f["pick"], "partido": f"{f['local']} vs {f['visita']}", "inicio": f["inicio"], "stake_pct": N.CFG["stake_pct"]} for f in elegidos]}
    N.guardar_json(D("picks_hoy.json"), picks_hoy)
    data = {"generado": ahora.strftime("%Y-%m-%d %H:%M UTC"), "cfg": {k: N.CFG[k] for k in ("edge_min", "edge_max", "ev_min", "ev_max", "max_picks", "stake_pct")}, "partidos_final": sum(p["final"] for p in partidos),
            "odds": {"estado": estado_odds, "consultado": (cu or {}).get("consultado"), "creditos_restantes": (cu or {}).get("creditos_restantes")}, "fixtures": fx, "equipos": equipos, "backtest": back,
            "mercado": N.evaluar_vs_mercado(preds, partidos), "registro": sorted(reg, key=lambda r: r["inicio"], reverse=True)[:80], "roi": N.roi_registro(reg), "picks_hoy": picks_hoy["picks"]}
    if bajar is N.bajar_partidos:   # solo en modo real (sin red en las pruebas); si falla, el panel sale igual
        try: data["jug"] = J.actualizar(datos, partidos, les, ahora)
        except Exception as e: print("⚠ jugadores NBA no agregados:", e)
    tpl = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "panel_tpl.html"), encoding="utf-8").read()
    os.makedirs(os.path.dirname(salida) or ".", exist_ok=True)
    open(salida, "w", encoding="utf-8").write(tpl.replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/")))
    print(f"🏀 NBA: {len(partidos)} partidos ({data['partidos_final']} finales), {len(fx)} próximos, {len(elegidos)} picks, cuotas: {estado_odds}")
    return data

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--datos", default="nba/data"); ap.add_argument("--salida", default="site/nba/index.html"); a = ap.parse_args()
    main(a.datos, a.salida)
