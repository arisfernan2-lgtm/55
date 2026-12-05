import re, numpy as np


def test_carga_completa(motor):
    for f in ("fit_count_model", "run_analysis_v4", "agregar_tendencias", "agregar_duelo", "agregar_casas", "calibrar_consejos", "ajustar_peso_mercado", "optimizar_parametros", "export_dashboard_v4"):
        assert callable(motor[f]), f


def test_la_celda_final_solo_usa_funciones_que_existen(motor):
    """Cada paso de 'Actualizar todo' (agregar_*, calibrar_*…) debe existir: evita que un parche rompa la corrida diaria."""
    nombres = set(re.findall(r'\("[^"]+", ([A-Za-z_]\w*)\)', motor["_final"])) | set(re.findall(r"lambda: ([A-Za-z_]\w*)\(", motor["_final"]))
    faltan = [n for n in nombres if n not in motor and n not in ("_f",)]
    assert not faltan, faltan


def test_peso_mercado_extremos(motor):
    """a=0 devuelve el mercado sin margen; a=1 devuelve el modelo."""
    P_mod = {k: np.array([v]) for k, v in dict(L=.5, X=.3, V=.2, O25=.6, U25=.4, O15=.8, O35=.3, BTTS=.5, U15=.2, U35=.7).items()}
    f3 = np.array([[.4, .3, .3]]); f2 = np.array([[.5, .5]]); P0 = {k: v.copy() for k, v in P_mod.items()}
    r0 = motor["blend_market_probs"](P0, P_mod, f3, f2, 0.0); r1 = motor["blend_market_probs"](P0, P_mod, f3, f2, 1.0)
    assert np.allclose([r0["L"][0], r0["X"][0], r0["V"][0]], [.4, .3, .3], atol=1e-6)
    assert np.allclose([r1["L"][0], r1["X"][0], r1["V"][0]], [.5, .3, .2], atol=1e-6)
    assert abs(r0["L"][0] + r0["X"][0] + r0["V"][0] - 1) < 1e-9


def test_reconstruir_historial_sin_ver_el_futuro(motor):
    """Reconstruye consejos de partidos ya jugados, los liquida y no se repite al correr dos veces."""
    import os, tempfile, pandas as pd, numpy as np
    from synth import liga_con_mercado
    h = liga_con_mercado(0.15, motor, seed=5, jornadas=60)
    h["date"] = h["date"] + (pd.Timestamp.now(tz="UTC").normalize() - pd.Timedelta(days=1) - h["date"].max())
    rng = np.random.default_rng(0); n = len(h)
    for c, mu in (("HST", 4.5), ("AST", 3.8), ("HS", 13), ("AS", 11), ("HC", 5), ("AC", 4.5), ("HY", 2), ("AY", 2), ("HF", 12), ("AF", 12)):
        h[c] = rng.poisson(mu, n)
    h["HR"] = 0; h["AR"] = 0; h["league"] = "Liga X"; h["season"] = "2526"; h["match_id"] = [f"X1_{d:%Y%m%d}_{a}_{b}" for d, a, b in zip(h["date"], h["home"], h["away"])]
    old = dict(motor["FDUK_LEAGUES"]); ruta = motor["BOLETOS_CFG"]["ruta"]; motor["FDUK_LEAGUES"]["X1"] = "Liga X"; motor["BOLETOS_CFG"]["ruta"] = os.path.join(tempfile.mkdtemp(), "b.json")
    try:
        n1 = motor["reconstruir_consejos"](h, dias=14)
        db = motor["_cargar"](); C = db["consejos"]
        assert n1 == len(C) and all(c["origen"] == "Reconstruido" for c in C)
        assert db["recon_hecho"] and all(c["fecha"] < pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%d") for c in C)
        if C: assert any(c["resultado"] in (0, 1) for c in C)          # ya liquidados con el resultado real
        assert motor["reconstruir_consejos"](h, dias=14) == 0           # segunda vez: nada nuevo
        assert len(motor["_cargar"]()["consejos"]) == len(C)
    finally:
        motor["FDUK_LEAGUES"].clear(); motor["FDUK_LEAGUES"].update(old); motor["BOLETOS_CFG"]["ruta"] = ruta
