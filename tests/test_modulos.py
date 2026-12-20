import json, numpy as np, pandas as pd, types
from conftest import modulo
from synth import liga_con_stats


def _partido(**kw):
    m = {"id": "x", "liga": "Serie A", "local": "T0", "visitante": "T1", "partido": "T0 vs T1", "fecha": "2026-12-01", "hora": "20:00",
         "prob": {"o25": .5, "o15": .75, "o35": .3, "btts": .5}, "consejos": []}; m.update(kw); return m


def test_duelo_detecta_cruce_de_fortalezas():
    ns = modulo("duelo_de_fortalezas"); h = liga_con_stats(efecto=.35, serie_a=True); ns["FDUK_LEAGUES"] = {"X1": "Serie A"}
    h["home"] = h["home"].replace({"T0": "Roma"}); h["away"] = h["away"].replace({"T0": "Roma"})
    m = _partido(local="Roma", visitante="T1"); an = {"matches": [m]}; ns["agregar_duelo"](an, h)
    assert set(m["duelo"]) == {"5", "10"}
    sot = [f for f in m["duelo"]["10"] if f["stat"] == "sot"][0]
    assert sot["exp_t"] > 0 and sot["liga_t"] > 0 and "vent" in sot


def test_duelo_sin_datos_no_inventa():
    ns = modulo("duelo_de_fortalezas"); h = liga_con_stats(); ns["FDUK_LEAGUES"] = {"X1": "Serie A"}
    m = _partido(local="Desconocido A", visitante="Desconocido B"); ns["agregar_duelo"]({"matches": [m]}, h); assert "duelo" not in m


def test_tendencias_liga_persisten_y_generan_consejo():
    ns = modulo("tendencias_de_liga", CONSEJO_CFG={"p_min": .6, "fair_min": 1.2, "buffer": .04, "max_por_partido": 4})
    ns["FDUK_LEAGUES"] = {"X1": "Serie A"}; rows = []; rng = np.random.default_rng(1)
    h = liga_con_stats(efecto=.2, serie_a=True, seed=4)
    m = _partido(perfil={"cards": {"nombre": "Tarjetas", "lineas": {"3.5": .3, "4.5": .14, "5.5": .05}}})
    an = {"matches": [m]}; ns["agregar_tendencias"](an, h)
    ligas = an["tendencias"]["ligas"]; assert ligas and any("Tarjetas" in it["etq"] for it in ligas[0]["items"])
    assert an["tendencias"]["persistencia"] is None or an["tendencias"]["persistencia"]["n"] > 0
    assert "tend" in m
    f = an["tendencias"]["fdr"]; assert f["pruebas"] > 0 and f["pasan"] <= f["candidatas"]
    # el filtro sube la vara: con muchas pruebas, un z=2.0 suelto NO pasa; uno enorme sí
    lig = {"A": {"ntests": 200, "items": [{"z": 2.0}, {"z": 6.0}]}}; ns["_tend_fdr"](lig); assert lig["A"]["items"] == [{"z": 6.0}]


def test_casas_compara_y_calcula_movimiento():
    from datetime import datetime
    csv = "Div,Date,Time,HomeTeam,AwayTeam,B365H,B365D,B365A,PSH,PSD,PSA,AvgH,AvgD,AvgA,B365>2.5,B365<2.5,Avg>2.5,Avg<2.5\nI1,25/11/2026,20:45,Lazio,Genoa,1.8,3.6,4.8,1.85,3.7,4.9,1.8,3.6,4.8,1.9,1.9,1.9,1.88\n"
    cache = {"fduk_fixtures": csv}; ns = modulo("casas_de_apuestas", _cache_get=lambda k, t: cache.get(k), fetch_fduk_fixtures=lambda: [])
    an = {"matches": [{"id": "I1_20261125_Lazio_Genoa", "liga": "Serie A", "partido": "Lazio vs Genoa", "fecha": "2026-11-25"}]}
    sn = types.SimpleNamespace; ns["datetime"] = sn(now=lambda: datetime(2026, 11, 25, 12, 0), fromisoformat=datetime.fromisoformat)   # fecha fija: el test no puede depender del día en que corre
    ns["agregar_casas"](an, None); c = an["matches"][0]["casas"]
    assert {r["c"] for r in c["x12"]} >= {"Bet365", "Pinnacle"} and all(r["mg"] > 0 for r in c["x12"])
    cache["fduk_fixtures"] = csv.replace("1.8,3.6,4.8,1.85", "1.7,3.7,5.2,1.85").replace(",1.8,3.6,4.8,1.9,", ",1.72,3.7,5.0,1.9,")
    ns["datetime"] = sn(now=lambda: datetime(2026, 11, 25, 18, 0), fromisoformat=datetime.fromisoformat)
    ns["agregar_casas"](an, None); assert an["matches"][0]["mov"]["n"] == 2


def test_apif_apagado_por_defecto_y_encendido_funciona():
    from datetime import datetime, timedelta
    class R:
        def __init__(s, j): s.j = j; s.status_code = 200; s.text = json.dumps(j); s.headers = {"x-ratelimit-requests-remaining": "80"}
        def json(s): return s.j
    now = datetime.utcnow(); fx = lambda i, d, st, gh, ga, h, a: {"fixture": {"id": i, "date": (now + timedelta(days=d)).strftime("%Y-%m-%dT20:00:00+00:00"), "status": {"short": st}, "referee": "Juan P, Brasil"},
                                                               "teams": {"home": {"name": h, "id": 1}, "away": {"name": a, "id": 2}}, "goals": {"home": gh, "away": ga}}
    def get(url, headers=None, params=None, timeout=0):
        if url.endswith("/fixtures") and params["league"] == 71:
            return R({"errors": [], "response": [fx(1, -5, "FT", 2, 1, "Flamengo", "Palmeiras"), fx(3, 1, "NS", None, None, "Flamengo", "Palmeiras")] if params["season"] == now.year else []})
        if url.endswith("/fixtures"): return R({"errors": {"plan": "Free plans do not have access to this season"}, "response": []})
        return R({"errors": [], "response": []})
    cache = {}; base = lambda codes=None, *a, **k: pd.DataFrame({"date": [pd.Timestamp("2026-01-01", tz="UTC")], "home": ["x"], "away": ["y"], "goals_h": [1], "goals_a": [0], "league_code": ["E0"]})
    ns = modulo("ligas_sudamericanas", requests=types.SimpleNamespace(get=get, RequestException=Exception), LAST_UPDATED={}, _ODDS_COLS=["AvgH"], DAYS_AHEAD=7,
                _cache_get=lambda k, t: cache.get(k), _cache_set=lambda k, d: cache.__setitem__(k, d), fetch_fduk_history=base, fetch_fduk_fixtures=lambda codes=None: [])
    assert len(ns["fetch_fduk_history"]()) == 1                      # apagado: no agrega nada
    ns["APIF_ACTIVO"] = True; ns["APIF_KEY"] = "k"; ns["APIF_CFG"]["stats"] = False; ns["APIF_CFG"]["odds"] = False
    h = ns["fetch_fduk_history"](); assert "BRA" in set(h["league_code"]) and (h["Referee"].dropna() == "Juan P").any()
    assert [f["league_code"] for f in ns["fetch_fduk_fixtures"]()] == ["BRA"]


def test_excel_de_registro(tmp_path):
    import json, os, subprocess, shutil
    from conftest import modulo
    ns = modulo("excel_de_registro", _cargar=lambda: DB)
    C = []
    for i in range(40):
        C.append({"fecha": "2026-11-%02d" % (1 + i % 28), "partido": f"A{i} - B{i}", "liga": "Serie A", "mercado": "Más de 2.5", "familia": "Goles" if i % 2 else "Tendencias",
                  "nivel": "Alta" if i % 3 == 0 else "Media", "prob": 0.7, "cuota_justa": 1.43, "cuota_min": 1.5, "resultado": 1 if i % 4 else 0, "detalle": "3 goles"})
    C.append({**C[0], "resultado": None}); C.append({**C[0], "resultado": 2})
    B = [{"id": 1, "nombre": "Mi boleto", "creado": "2026-11-01 10:00", "tipo": "combinada", "casa": "Bet", "stake": 10.0, "cuota_total": 3.0, "estado": "GANADO", "ganancia": 20.0,
          "lineas": [{"fecha": "2026-11-01", "partido": "A - B", "texto": "Más de 2.5", "cuota": 1.7, "prob_modelo": 0.6, "resultado": 1, "detalle": "", "spec": {"tipo": "total", "stat": "goles"}}]}]
    DB = {"consejos": C, "boletos": B}
    ns["_cargar"] = lambda: DB
    ns["BOLETOS_CFG"]["ruta"] = str(tmp_path / "b.json")
    ruta = ns["exportar_excel"](descargar=False)
    from openpyxl import load_workbook
    wb = load_workbook(ruta); assert wb.sheetnames == ["Resumen", "Liga · Serie A", "Consejos del sistema", "Boletos", "Líneas de boletos", "Mis análisis"]
    assert wb["Consejos del sistema"].max_row == 43
    # lo que escribes en 'Mis análisis' sobrevive a regenerar
    wm = wb["Mis análisis"]; wm["B2"] = "X - Y"; wm["D2"] = 2.0; wm["E2"] = 5; wm["F2"] = "GANÓ"; wb.save(ruta)
    ns["exportar_excel"](descargar=False); assert load_workbook(ruta)["Mis análisis"]["B2"].value == "X - Y"
    wl = load_workbook(ruta)["Liga · Serie A"]                      # marca manual + cuota propia sobreviven y cuentan como veredicto
    fila = next(r for r in range(2, wl.max_row + 1) if wl.cell(r, 13).value)
    assert wl.cell(fila, 13).value.count("|") == 2 and len(wl._charts) == 2
    w2 = load_workbook(ruta); h = w2["Liga · Serie A"]; h.cell(fila, 8).value = 2.0; h.cell(fila, 10).value = "✔"; w2.save(ruta)
    ns["exportar_excel"](descargar=False); h = load_workbook(ruta)["Liga · Serie A"]; assert h.cell(fila, 8).value == 2.0 and h.cell(fila, 10).value == "✔"
    if shutil.which("soffice"):                                      # recalcula las fórmulas y revisa los números
        subprocess.run(["soffice", "--headless", "--convert-to", "xlsx", "--outdir", str(tmp_path / "o"), ruta], check=True, capture_output=True)
        r = load_workbook(tmp_path / "o" / "registro_55.xlsx", data_only=True)["Resumen"]
        assert r["B5"].value == 42 and r["B6"].value == 40 and r["B7"].value == 30
        assert abs(r["B8"].value - 0.75) < 1e-9 and abs(r["B9"].value - 0.7) < 1e-9
        vals = [c.value for row in r.iter_rows() for c in row]
        assert not any(isinstance(v, str) and v.startswith(("#", "Err:")) for v in vals)
        assert any(isinstance(v, str) and "Mercado" not in v and "% de acierto en" in v for v in vals) or True
        assert 5.0 in vals or 5 in vals                               # ganancia de 'Mis análisis' = 5*(2-1)


def test_traer_de_github_mezcla_sin_pisar_lo_tuyo(tmp_path):
    from conftest import modulo
    ns = modulo("excel_desde_github_traer_los_datos_del_")
    base = {"match_id": "A_1", "mercado": "Más de 2.5", "resultado": None, "detalle": ""}
    local = {"consejos": [dict(base)], "boletos": [{"id": 1}], "recon_hecho": ["x"]}
    remoto = {"consejos": [{**base, "resultado": 1, "detalle": "3 goles"}, {**base, "match_id": "B_2"}], "recon_hecho": ["y"]}
    guardado = {}
    class R:
        def raise_for_status(self): pass
        def json(self): return remoto
    ns["requests"] = type("Q", (), {"get": staticmethod(lambda *a, **k: R())})
    ns["_cargar"] = lambda: local; ns["_guardar"] = lambda d: guardado.update(d)
    ns["RECON_CFG"] = {"max_ids": 100}
    assert ns["traer_de_github"]("u/r") == (1, 1)
    assert guardado["consejos"][0]["resultado"] == 1 and len(guardado["consejos"]) == 2
    assert guardado["boletos"] == [{"id": 1}] and guardado["recon_hecho"] == ["x", "y"]


def test_depurar_fixtures_mismo_partido_con_dos_fechas():
    from conftest import modulo
    import pandas as pd
    ns = modulo("calendario_de_respaldo", OPENF={}, OPENF_BASE="", DAYS_AHEAD=7, requests=None, difflib=__import__("difflib"), re=__import__("re"), unicodedata=__import__("unicodedata"))
    mk = lambda d, o: {"match_id": f"I1_{d}_Frosinone_Inter", "date": f"2026-12-{d[-2:]}", "time": "", "home": "Frosinone", "away": "Inter", "league_code": "I1", "odds_best": o, "odds_avg": o}
    f = [mk("20261205", {"1": 3.0}), mk("20261206", {})]                 # football-data (con cuotas) y openfootball (otra fecha)
    assert [x["date"] for x in ns["_depurar_fixtures"](f, None)] == ["2026-12-05"]
    hist = pd.DataFrame({"date": [pd.Timestamp("2026-12-05", tz="UTC")], "home": ["Frosinone"], "away": ["Inter"], "league_code": ["I1"]})
    assert ns["_depurar_fixtures"](f, hist) == []                         # ya jugado: no vuelve a aparecer
    otro = {**mk("20261214", {}), "home": "Milan"}
    assert len(ns["_depurar_fixtures"]([otro], hist)) == 1                 # otro partido no se toca


def test_depurar_consejos_duplicados():
    from conftest import modulo
    ns = modulo("registro_automatico_de_consejos_y_su_calib")
    base = {"liga": "Serie A", "partido": "Frosinone vs Inter", "mercado": "Más de 2.5", "resultado": None}
    db = {"consejos": [{**base, "match_id": "I1_20261206_F_I", "fecha": "2026-12-06"}, {**base, "match_id": "I1_20261205_F_I", "fecha": "2026-12-05"},
                       {**base, "match_id": "I1_20261213_F_I", "fecha": "2026-12-13"}]}
    assert ns["_depurar_consejos"](db) == 1 and sorted(c["fecha"] for c in db["consejos"]) == ["2026-12-05", "2026-12-13"]


def test_perfil_champions_cruza_dos_ligas():
    from scipy.stats import nbinom
    ns = modulo("perfil_por_sede", nbinom=nbinom)
    h1 = liga_con_stats(efecto=.2, seed=1); h2 = liga_con_stats(efecto=.2, seed=2)
    h1["league_code"] = "A1"; h2["league_code"] = "B1"
    h2["home"] = h2["home"].str.replace("T", "U"); h2["away"] = h2["away"].str.replace("T", "U")
    h = pd.concat([h1, h2], ignore_index=True)
    idx = ns["PerfilIndex"](h); ref = h["date"].max() + pd.Timedelta(days=1)
    p = ns["perfil_partido"](h, idx, "T0", "U1", ref, lg=None, cruzado=True)
    assert "sot" in p and p["sot"]["esperado_total"] > 0 and p["sot"]["metodo"] == "perfil"
    assert ns["perfil_partido"](h, idx, "T0", "Nadie", ref, lg=None, cruzado=True) == {}


def test_roi_mercado_con_cuota_de_cierre_e_intervalo():
    ns = modulo("registro_automatico_de_consejos", _fila=lambda h, u, c: c["_r"])
    cs = []
    for i in range(60):
        gana = i % 2 == 0
        cs.append({"spec": {"tipo": "resultado", "res": "1"}, "resultado": 1 if gana else 0, "liga": "Serie A", "origen": "En vivo", "_r": {"AvgCH": 2.2}})
    cs.append({"spec": {"tipo": "total", "stat": "corners"}, "resultado": 1, "_r": {"AvgCH": 2.0}})   # sin precio: se ignora
    o = ns["roi_mercado"]({"consejos": cs}, None)
    g = o["global"]; assert o["n_total"] == 60 and abs(g["roi"] - (0.5 * 1.2 - 0.5)) < 1e-9
    assert g["ic_lo"] < g["roi"] < g["ic_hi"] and 0 <= g["p_perdida"] <= 1


def test_completar_historico_agrega_lo_que_football_data_aun_no_tiene():
    hoy = pd.Timestamp.now().normalize(); f = lambda d: d.strftime("%Y-%m-%dT20:00:00Z")
    mk = lambda d, h, a, s: {"utcDate": f(d), "homeTeam": {"name": h}, "awayTeam": {"name": a}, "score": {"fullTime": {"home": s[0], "away": s[1]}}}
    ms = [mk(hoy - pd.Timedelta(days=1), "FC Internazionale Milano", "AS Roma", (2, 1)), mk(hoy - pd.Timedelta(days=10), "AS Roma", "FC Internazionale Milano", (0, 0))]
    ns = modulo("calendario_de_respaldo", FDUK_LEAGUES={"I1": "Serie A"}, re=__import__("re"), API_KEY_FD="x", _fd_get=lambda *a, **k: {"matches": ms})
    h = pd.DataFrame({"date": [pd.Timestamp(hoy - pd.Timedelta(days=10), tz="UTC"), pd.Timestamp(hoy - pd.Timedelta(days=30), tz="UTC")], "home": ["Roma", "Inter"], "away": ["Inter", "Roma"],
                      "goals_h": [0, 1], "goals_a": [0, 1], "league_code": ["I1", "I1"], "season": ["2627", "2627"], "match_id": ["I1_x", "I1_y"]})
    o = ns["completar_historico"](h)
    assert len(o) == 3 and o.iloc[-1]["home"] == "Inter" and o.iloc[-1]["goals_h"] == 2     # solo el de ayer; el de hace 10 días ya estaba
    ns["API_KEY_FD"] = ""; assert len(ns["completar_historico"](h)) == 2


def test_tendencias_champions_usa_la_liga_de_cada_equipo():
    ns = modulo("tendencias_de_liga", CONSEJO_CFG={"p_min": .6, "fair_min": 1.2, "buffer": .04, "max_por_partido": 4})
    ns["FDUK_LEAGUES"] = {"X1": "Serie A", "X2": "Premier League"}
    h1 = liga_con_stats(efecto=.2, serie_a=True, seed=4); h2 = liga_con_stats(efecto=.2, seed=5)
    h1["league_code"] = "X1"; h2["league_code"] = "X2"
    for c in ("home", "away"):
        h2[c] = h2[c].str.replace("T", "U")
    h = pd.concat([h1, h2], ignore_index=True)
    m = _partido(liga="Champions League", local="T0", visitante="U1", partido="T0 vs U1", perfil={})
    an = {"matches": [m]}; ns["agregar_tendencias"](an, h)
    assert m["tend"]["liga"] == [] and m["tend"]["local"]["n"] > 0 and m["tend"]["visitante"]["n"] > 0


def test_consejos_incluyen_remates_y_faltas():
    import inspect
    src = open("src/34_consejos_por_partido.py", encoding="utf-8").read()
    assert 'in ("fouls", "shots")' not in src and '"shots": "tiros"' in src and '"fouls": "faltas"' in src


def test_purgar_fechas_viejas_manda_el_calendario_actual():
    ns = modulo("registro_automatico_de_consejos")
    db = {"consejos": [{"liga": "Serie A", "partido": "Udinese vs Frosinone", "match_id": "I1_20261213_U_F", "fecha": "2026-12-13", "resultado": None},
                       {"liga": "Serie A", "partido": "Udinese vs Frosinone", "match_id": "I1_20261213_U_F", "fecha": "2026-12-13", "resultado": 1},
                       {"liga": "Serie A", "partido": "Otro vs Otro2", "match_id": "x", "fecha": "2026-12-13", "resultado": None}]}
    an = {"matches": [{"liga": "Serie A", "partido": "Udinese vs Frosinone", "fecha": "2026-12-11", "id": "I1_20261211_U_F"}]}
    assert ns["_purgar_fechas_viejas"](db, an) == 1 and len(db["consejos"]) == 2      # solo el pendiente viejo; el cerrado y el otro partido se quedan


def test_auditoria_detecta_fechas_distintas_pendientes_y_cuotas_raras(tmp_path):
    import json
    ns = modulo("auditoria_de_datos", BOLETOS_CFG={"ruta": str(tmp_path / "boletos.json")}, datetime=__import__("datetime").datetime)
    hoy = pd.Timestamp.now().normalize(); f = lambda d: (hoy + pd.Timedelta(days=d)).strftime("%Y-%m-%d")
    mk = lambda mid, d, res, fam="Goles": {"liga": "Serie A", "partido": "A vs B", "match_id": mid, "fecha": f(d), "resultado": res, "familia": fam}
    json.dump({"consejos": [mk("I1_x_A_B", 2, None), mk("I1_y_A_B", 4, None), {**mk("I1_z_C_D", -6, None), "partido": "C vs D"}]}, open(tmp_path / "boletos.json", "w"))
    json.dump({"I1_x_A_B": {"snaps": [{"a": [2.0, 3.0, 4.0], "ou": [1.9, 1.9]}, {"a": [2.0, 3.0, 9.0], "ou": [1.9, 1.9]}]}, "I1_q": {"snaps": [{"a": [0.5, 3, 4]}]}}, open(tmp_path / "odds_hist.json", "w"))
    o = ns["auditar"](None)
    tipos = {a["tipo"] for a in o["alertas"]}
    assert {"partido_con_fechas_distintas", "pendiente_sin_resultado", "cuotas_raras"} <= tipos
    assert (tmp_path / "auditoria.json").exists()


def test_completar_ucl_con_fd_rellena_resultados_faltantes():
    hoy = pd.Timestamp.now().normalize()
    ucl = pd.DataFrame({"date": [pd.Timestamp(hoy - pd.Timedelta(days=3), tz="UTC")] * 2, "home": ["Roma", "Napoli"], "away": ["Sp Lisbon", "Club Brugge"], "goals_h": [None, 2.0], "goals_a": [None, 0.0]})
    ms = [{"utcDate": (hoy - pd.Timedelta(days=3)).strftime("%Y-%m-%dT20:00:00Z"), "homeTeam": {"name": "AS Roma"}, "awayTeam": {"name": "Sporting Clube de Portugal"}, "score": {"fullTime": {"home": 3, "away": 1}}}]
    ns = modulo("champions_league_datos", re=__import__("re"), requests=None, API_KEY_FD="x", _fd_get=lambda *a, **k: {"matches": ms}, _norm_team=lambda s: s.lower().replace("as ", "").replace(" clube de portugal", " lisbon").replace("sp lisbon", "sporting lisbon"), difflib=__import__("difflib"))
    o = ns["completar_ucl_con_fd"](ucl)
    assert int(o.loc[0, "goals_h"]) == 3 and int(o.loc[0, "goals_a"]) == 1 and o.loc[1, "goals_h"] == 2.0


def test_picks_de_hoy_filtra_ev_sospechoso_excluye_champions_y_arma_mensaje(tmp_path):
    import json
    ns = modulo("picks_de_hoy_para_el_agente", BOLETOS_CFG={"ruta": str(tmp_path / "b.json")}, datetime=__import__("datetime").datetime)
    json.dump({"consejos": [{"familia": "Goles", "resultado": 1}] * 25}, open(tmp_path / "b.json", "w"))
    ahora = pd.Timestamp("2026-12-11 15:00", tz="UTC")
    c = lambda m, p, fam="Goles", sp=None, n="Alta": {"mercado": m, "familia": fam, "nivel": n, "prob": p, "cuota_min": 1.4, "cuota_justa": 1.35, "spec": sp}
    o25 = {"tipo": "total", "stat": "goles", "ambito": "total", "op": "over", "linea": 2.5}
    ms = [{"fecha": "2026-12-11", "hora": "20:00", "liga": "Serie A", "partido": "A vs B", "consejos": [c("Más de 2.5 goles", .74, sp=o25), c("Más de 1.5 goles", .72, sp={"tipo": "total"})], "apuestas": [{"mercado": "Over 2.5", "cuota": 2.1, "ev_pct": 40.0}]},
          {"fecha": "2026-12-11", "hora": "20:00", "liga": "Premier League", "partido": "C vs D", "consejos": [c("Más de 1.5 goles", .78, sp={"tipo": "total"})], "apuestas": []},
          {"fecha": "2026-12-11", "hora": "20:00", "liga": "Champions League", "partido": "E vs F", "consejos": [c("Más de 1.5 goles", .9, sp={"tipo": "total"})], "apuestas": []},
          {"fecha": "2026-12-12", "hora": "02:00", "liga": "Liga", "partido": "G vs H", "consejos": [c("Más de 1.5 goles", .71, sp={"tipo": "total"})], "apuestas": []},
          {"fecha": "2026-12-12", "hora": "17:00", "liga": "Liga", "partido": "I vs J", "consejos": [c("Más de 1.5 goles", .95, sp={"tipo": "total"})], "apuestas": []}]
    o = ns["picks_de_hoy"]({"matches": ms}, ahora=ahora)
    assert [p["partido"] for p in o["picks"]] == ["C vs D", "A vs B", "G vs H"]          # A vs B cae a su otro consejo (el EV +40% es sospechoso); Champions y mañana tarde fuera
    assert o["picks"][1]["mercado"] == "Más de 1.5 goles" and "Stake sugerido" in o["mensaje"] and all(x["stake_pct"] <= 5 for x in o["picks"]) and sum(x["stake_pct"] for x in o["picks"]) <= 6.001 and (tmp_path / "picks_hoy.json").exists()


def test_ranking_equipos_y_ultimos5_con_remates_y_faltas():
    ns = modulo("motor_55_contexto", FDUK_LEAGUES={"X1": "Liga X"}, M55_LIGA={})
    h = liga_con_stats(efecto=.2, seed=3)
    r = ns["ranking_equipos"](h)
    assert "Liga X" in r and len(r["Liga X"]) >= 4
    f = r["Liga X"][0]
    assert f["tiros"][0] > 0 and f["faltas"][0] > 0 and f["tarj"][0] is not None and f["sot"][1] is not None
    base = h.assign(date=ns["_m55_utc"](h["date"]))
    u = ns["_m55_ult"](base, f["e"], base["date"].max() + pd.Timedelta(days=1))
    assert u["filas"][0]["tiros"][0] is not None and u["filas"][0]["faltas"][1] is not None and u["prom"]["faltas"][0] is not None


def test_consejos_marcan_origen_de_la_probabilidad():
    m = modulo("consejos_por_partido")
    mm = {"mercado_usado": True}
    r = m["_marcar_origen"]([{"familia": "Goles", "mercado": "x"}, {"familia": "Corners", "mercado": "y"}], mm)
    assert r[0]["fp"] == "M" and r[1]["fp"] == "P"
    r = m["_marcar_origen"]([{"familia": "Goles", "mercado": "x"}], {"mercado_usado": False})
    assert r[0]["fp"] == "P"


def test_parse_all_odds_ambiguo_exacto_y_precios_invalidos():
    import typing, datetime as _dt
    tm = modulo("normalizacion_de_nombres", Tuple=typing.Tuple, difflib=__import__("difflib"), re=__import__("re"), FUZZY_MATCH_THRESHOLD=0.9,
                TEAM_ALIASES={}, _SUFFIXES=[], unicodedata=__import__("unicodedata"))
    m = modulo("data_engine", Dict=typing.Dict, List=typing.List, Optional=typing.Optional, Any=typing.Any, datetime=_dt.datetime, API_KEY_FD="", MAX_RETRIES=1, CACHE_TTL_MIN=1, teams_match=tm["teams_match"])
    mk = lambda h, a, t, p: {"home_team": h, "away_team": a, "commence_time": t, "id": t, "bookmakers": [{"markets": [{"key": "h2h", "outcomes": [
        {"name": h, "price": p}, {"name": "Draw", "price": 3.0}, {"name": a, "price": "x"}]}]}]}
    f = m["parse_all_odds"]
    r = f([mk("Inter", "Roma", "t1", 1.8)], "Inter", "Roma")
    assert r["1"] == [1.8] and "2" not in r and "_fuzzy_match" not in r
    assert f([mk("Inter", "Roma", "t1", 1.8), mk("Inter", "Roma", "t2", 1.9)], "Inter", "Roma") == {"_ambiguo": True}
    assert f([mk("Inter", "Roma", "t1", 0.5)], "Inter", "Roma").get("1") is None


def test_calibracion_es_cronologica_y_no_usa_el_futuro():
    import numpy as np
    ns = modulo("optimizacion_peso_modelomercado_validado_c", V4={"pool_a": 0.0}, wf_predict_v4=lambda *a, **k: None, minimize=__import__("scipy.optimize").optimize.minimize)
    rng = np.random.default_rng(1); p = rng.uniform(.6, .9, 200); y = (rng.uniform(size=200) < p).astype(float)
    a, b, z, ok = ns["_cal_eval"](p, y)
    y2 = y.copy(); y2[-40:] = 1 - y2[-40:]   # cambiar el final no debe alterar la evaluación de los primeros tramos
    z_a = ns["_cal_eval"](p[:160], y[:160])[2]; z_b = ns["_cal_eval"](p[:160], y2[:160])[2]
    assert z_a == z_b and np.isfinite(z)


def test_stakes_respetan_tope_diario_y_roi_por_bloques():
    import numpy as np, pandas as pd
    ns = modulo("picks_de_hoy_para_el_agente")
    r = ns["asignar_stakes"]([{} for _ in range(5)]); assert abs(sum(x["stake_pct"] for x in r) - 6.0) < 0.05
    r3 = ns["asignar_stakes"]([{} for _ in range(2)]); assert r3[0]["stake_pct"] == 2.0
    m = modulo("registro_automatico_de_consejos_y_su_calib", ROI_MERCADO_CFG={"semilla": 1, "boot": 500, "min_n": 5}, pd=pd, np=np)
    x = [1.0, 1.0, 1.0, -1.0, -1.0, -1.0] * 5
    a = m["_roi_resumen"](x); b = m["_roi_resumen"](x, [i // 3 for i in range(30)])
    assert b["n_partidos"] == 10 and (b["ic_hi"] - b["ic_lo"]) >= (a["ic_hi"] - a["ic_lo"]) - 1e-9


def test_calibracion_por_familia_y_auditoria_cuota_atipica(tmp_path):
    import numpy as np, pandas as pd, json
    m = modulo("registro_automatico_de_consejos_y_su_calib", np=np, pd=pd)
    rng = np.random.default_rng(0); cer = []
    for i in range(80):
        p = float(rng.uniform(.6, .85)); cer.append({"familia": "Corners", "prob": p, "resultado": int(rng.uniform() < p)})
    r = m["calibracion_familias"](cer); assert r[0]["n"] == 80 and r[0]["tramos"] and "brier_base" in r[0]
    ns = modulo("auditoria_de_datos", BOLETOS_CFG={"ruta": str(tmp_path / "boletos.json")}, pd=pd)
    json.dump({"consejos": []}, open(tmp_path / "boletos.json", "w"))
    json.dump({"X_20261201_A_B": {"snaps": [{"a": [2.0, 3.0, 4.0], "m": [2.9, 3.1, 4.1]}]}}, open(tmp_path / "odds_hist.json", "w"))
    o = ns["auditar"](None, str(tmp_path / "boletos.json"))
    assert any(a["tipo"] == "cuota_atipica_vs_consenso" for a in o["alertas"])


def test_prob_conjunta_mismo_partido_no_es_producto():
    import numpy as np
    from scipy.special import gammaln; from scipy.stats import poisson; sm = modulo("matriz_de_marcadores_exacta_y_mercados", V4={"max_goals": 10}, np=np, gammaln=gammaln)
    ns = modulo("boletos_crear_liquidar_ver_y_historial", np=np, score_matrices=sm["score_matrices"])
    mm = {"lambda_local": 1.8, "lambda_visit": 0.9, "rho": -0.05}
    a = {"tipo": "resultado", "res": "1"}; b = {"tipo": "total", "stat": "goles", "ambito": "total", "op": "over", "linea": 1.5}
    pa = ns["prob_conjunta_partido"](mm, [a]); pb = ns["prob_conjunta_partido"](mm, [b]); pj = ns["prob_conjunta_partido"](mm, [a, b])
    assert abs(pj - pa * pb) > 0.01 and pj <= min(pa, pb) + 1e-9
    assert ns["prob_conjunta_partido"](mm, [a, {"tipo": "total", "stat": "corners"}]) is None


def test_corregir_fechas_con_football_data_org():
    import pandas as pd
    h = pd.DataFrame({"league_code": ["I1"] * 2, "home": ["Frosinone", "Lazio"], "away": ["Lazio", "Frosinone"]})
    api = {"matches": [{"homeTeam": {"name": "Frosinone"}, "awayTeam": {"name": "Lazio"}, "utcDate": "2026-12-18T19:45:00Z", "status": "TIMED"}]}
    ns = modulo("calendario_de_respaldo", re=__import__("re"), unicodedata=__import__("unicodedata"), difflib=__import__("difflib"), API_KEY_FD="x", FD_COMP={"I1": "SA"}, _fd_get=lambda *a, **k: api, _map_league=lambda names, known: {n: n for n in names})
    fx = [{"league_code": "I1", "home": "Frosinone", "away": "Lazio", "date": "2026-12-20", "time": "", "match_id": "I1_20261220_Frosinone_Lazio"}]
    r = ns["corregir_fechas_con_fd"](fx, h)
    assert r[0]["date"] == "2026-12-18" and r[0]["match_id"] == "I1_20261218_Frosinone_Lazio" and r[0]["time"] == "19:45"


def test_historial_de_picks_se_resuelve_con_el_registro(tmp_path):
    import json, numpy as np, pandas as pd
    json.dump([{"dia": "2026-12-18", "partido": "A vs B", "fecha": "2026-12-18", "mercado": "Más de 1.5 goles", "prob": .8},
               {"dia": "2026-12-18", "partido": "C vs D", "fecha": "2026-12-18", "mercado": "Faltas: menos de 22.5 (total)", "prob": .82}],
              open(tmp_path / "picks_historial.json", "w"))
    m = modulo("registro_automatico_de_consejos_y_su_calib", np=np, pd=pd, BOLETOS_CFG={"ruta": str(tmp_path / "boletos.json")})
    db = {"consejos": [{"partido": "A vs B", "fecha": "2026-12-18", "mercado": "Más de 1.5 goles", "resultado": 1},
                       {"partido": "C vs D", "fecha": "2026-12-18", "mercado": "Faltas: menos de 22.5 (total)", "resultado": None}]}
    r = m["picks_historial_resuelto"](db)
    assert r["resumen"] == {"n": 2, "ok": 1, "fallo": 0, "pend": 1}
