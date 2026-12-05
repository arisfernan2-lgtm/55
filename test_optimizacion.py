import numpy as np
from synth import liga_con_mercado, liga_con_stats
from conftest import modulo


def _preparar(motor):
    motor.update(M55={"refit_dias": 14}, _m55_utc=lambda s: __import__("pandas").to_datetime(s, utc=True)); motor["V4"]["refit_days"] = 14; motor["_WF_MEMO"] = {}


def test_peso_mercado_cero_si_el_mercado_es_casi_perfecto_y_sube_si_es_ruidoso(motor, tmp_path):
    _preparar(motor); motor["BOLETOS_CFG"]["ruta"] = str(tmp_path / "b.json"); a0, a1 = motor["V4"].get("pool_a"), motor["V4"].get("pool_a_1x2")
    try:
        r = motor["ajustar_peso_mercado"](liga_con_mercado(0.02, motor), refrescar=True); assert r["a_1x2"] == 0.0 and r["a_ou"] == 0.0
        motor["_WF_MEMO"] = {}; r = motor["ajustar_peso_mercado"](liga_con_mercado(0.30, motor), refrescar=True); assert r["a_1x2"] > 0 and r["activo"]
    finally:
        motor["V4"]["pool_a"] = a0; motor["V4"].pop("pool_a_1x2", None) if a1 is None else motor["V4"].__setitem__("pool_a_1x2", a1)


def test_calibracion_corrige_sobreconfianza_y_respeta_lo_calibrado(motor):
    rng = np.random.default_rng(5)
    def db(sesgo): return {"consejos": [{"familia": "Corners" if i % 2 else "Goles", "prob": (p := rng.uniform(.6, .85)), "resultado": int(rng.random() < p - sesgo)} for i in range(900)]}
    cfg = motor["CONSEJO_CFG"]
    def correr(sesgo):
        motor["_cargar"] = lambda d=db(sesgo): d
        m = {"id": "1", "partido": "A vs B", "fecha": "2026-12-01", "hora": "20:00", "liga": "X", "local": "A", "visitante": "B",
             "consejos": [{"mercado": "C", "familia": "Corners", "prob": .78, "cuota_justa": 1.28, "cuota_min": 1.35, "nivel": "Alta", "por_que": [], "spec": {}}]}
        an = {"matches": [m]}; motor["calibrar_consejos"](an); return m["consejos"], an["calibracion"]
    orig = motor["_cargar"]
    try:
        c, cal = correr(0.12); assert c and c[0]["prob"] < .78 and c[0]["prob_cruda"] == .78
        c, cal = correr(0.0); assert c[0]["prob"] == .78 and "prob_cruda" not in c[0]
    finally:
        motor["_cargar"] = orig


def test_parametros_validados_distinguen_efecto_real_de_ruido():
    ns = modulo("parametros_validados"); ns2 = modulo("duelo_de_fortalezas"); ns3 = modulo("tendencias_de_liga")
    for k in ("DUELO_CFG", "_DUELO_STATS", "_duelo_tabla"): ns[k] = ns2[k]
    ns["TEND_CFG"] = ns3["TEND_CFG"]
    con = ns["optimizar_parametros"](liga_con_stats(.30), refrescar=True); sin = ns["optimizar_parametros"](liga_con_stats(0.0), refrescar=True)
    assert con["duelo"]["10"]["por_estadistica"]["sot"] > 8                       # con efecto real mejora claramente
    assert abs(sin["duelo"]["10"]["por_estadistica"]["sot"]) < 3 and sin["duelo"]["10"]["k"] >= con["duelo"]["10"]["k"]   # sin efecto: no mejora y encoge más
