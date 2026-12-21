import sys, pathlib, datetime as dt, json
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "nba"))
import nba_core as N

def mk(i, d, h, a, ph, pa, fin=True):
    return {"id": str(i), "fecha": f"{d}T01:00Z", "local": h, "visita": a, "pl": ph if fin else None, "pv": pa if fin else None, "final": fin}

def liga():
    P = []; i = 0; eq = ["A", "B", "C", "D"]
    for dia in range(1, 29):
        for h, a in (("A", "B"), ("C", "D")) if dia % 2 else (("B", "C"), ("D", "A")):
            i += 1; P.append(mk(i, f"2026-11-{dia:02d}", h, a, 120 if h == "A" else 105, 100 if a != "A" else 118))
    return P

def test_modelo_aprende_quien_es_mejor_y_backtest_calibra():
    est, bt = N.construir_estado(liga())
    assert est["elo"]["A"] > est["elo"]["B"] and est["elo"]["A"] > N.CFG["elo0"]
    p = N.prediccion(est, "A", "B"); assert p["p_local"] > 0.6 and 0 < p["p_local"] < 1
    r = N.evaluar_backtest(bt); assert r["n"] > 0 and 0 <= r["brier"] <= 1

def test_descanso_b2b_baja_la_prob():
    est, _ = N.construir_estado(liga()); f = max(est["ult"].values()) + dt.timedelta(days=1); est["ult"]["C"] = f - dt.timedelta(days=6)
    assert N.prediccion(est, "A", "C", f)["p_local"] < N.prediccion(est, "A", "C", f + dt.timedelta(days=3))["p_local"]

def game(h, a, ph=-110):
    bm = lambda ml, sp, tt: {"markets": [{"key": "h2h", "outcomes": [{"name": h, "price": ml[0]}, {"name": a, "price": ml[1]}]},
        {"key": "spreads", "outcomes": [{"name": h, "price": sp, "point": -5.5}, {"name": a, "price": sp, "point": 5.5}]},
        {"key": "totals", "outcomes": [{"name": "Over", "price": tt, "point": 230.5}, {"name": "Under", "price": tt, "point": 230.5}]}]}
    return {"home_team": h, "away_team": a, "commence_time": "2026-12-21T01:00:00Z", "bookmakers": [bm((1.6, 2.4), 1.91, 1.91), bm((1.62, 2.35), 1.9, 1.92)]}

def test_cuotas_quitan_margen_y_candidatos():
    cu = N.resumen_cuotas(game("A", "B")); assert 0.55 < cu["ml"]["p_local"] < 0.65 and cu["sp"]["linea"] == -5.5 and cu["tt"]["linea"] == 230.5
    assert cu["ml"]["mejor_local"] == 1.62
    pred = {"p_local": 0.75, "margen": 9.0, "total": 236.0}
    c = N.candidatos(pred, cu); assert {x["mercado"] for x in c} == {"Ganador", "Hándicap", "Total"}
    g = [x for x in c if x["mercado"] == "Ganador" and x["seleccion"] == "A"][0]; assert g["edge"] > 0.1 and g["ev_pct"] > 15
    assert all(N.CFG["edge_min"] <= x["edge"] <= N.CFG["edge_max"] for x in N.elegir_picks(c))

def test_liquidacion_ganador_handicap_total():
    P = [mk(1, "2026-12-20", "A", "B", 110, 100)]
    reg = [{"game_id": "1", "mercado": "Ganador", "seleccion": "A", "linea": None, "cuota": 1.6, "resultado": None},
           {"game_id": "1", "mercado": "Hándicap", "seleccion": "A", "linea": -10, "cuota": 1.9, "resultado": None},
           {"game_id": "1", "mercado": "Hándicap", "seleccion": "B", "linea": 10, "cuota": 1.9, "resultado": None},
           {"game_id": "1", "mercado": "Total", "seleccion": "Más", "linea": 210, "cuota": 1.9, "resultado": None}]
    N.liquidar(reg, P); assert [r["resultado"] for r in reg] == [1, 2, 2, 2]
    assert reg[3]["resultado"] == 2 and N.roi_registro(reg)["n"] == 1

def test_cuota_una_vez_al_dia(tmp_path):
    llamadas = []
    class R:
        status_code = 200; headers = {"x-requests-remaining": "490"}
        def json(self): return [game("A", "B")]
    def get(*a, **k): llamadas.append(1); return R()
    ahora = dt.datetime(2026, 12, 20, 12, tzinfo=dt.timezone.utc); ruta = str(tmp_path / "o.json")
    c, e = N.cuotas_cache("k", ruta, ahora, get); assert e == "nueva" and len(llamadas) == 1
    c, e = N.cuotas_cache("k", ruta, ahora + dt.timedelta(hours=5), get); assert e == "cache" and len(llamadas) == 1
    c, e = N.cuotas_cache("k", ruta, ahora + dt.timedelta(hours=25), get); assert e == "nueva" and len(llamadas) == 2

def test_run_completo_offline(tmp_path):
    import run
    ahora = dt.datetime(2026, 12, 20, 12, tzinfo=dt.timezone.utc); P = {p["id"]: p for p in liga()}
    P["99"] = {"id": "99", "fecha": "2026-12-21T01:00Z", "local": "A", "visita": "B", "pl": None, "pv": None, "final": False}
    d = run.main(str(tmp_path), str(tmp_path / "x" / "index.html"), ahora, bajar=lambda a, b: P, lesiones=lambda: {"B": [{"jugador": "X", "estado": "Out", "detalle": "rodilla"}]}, clave="")
    assert d["fixtures"] and d["fixtures"][0]["les_visita"][0]["jugador"] == "X"
    assert "NBA" in (tmp_path / "x" / "index.html").read_text(encoding="utf-8") and "__DATA__" not in (tmp_path / "x" / "index.html").read_text(encoding="utf-8")
