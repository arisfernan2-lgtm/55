import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "resumen"))
import resumen_diario as R

PICKS = {"picks": [{"partido": "A vs B", "liga": "L", "mercado": "Más de 1.5 goles", "prob": 0.82, "cuota_min": 1.28, "stake_pct": 2.0}]}

def test_plantilla_incluye_picks_ayer_y_aviso():
    hist = {"lista": [{"dia": "2026-12-26", "resultado": 1}, {"dia": "2026-12-26", "resultado": 0}, {"dia": "2026-12-26", "resultado": None}], "resumen": {"ok": 1, "fallo": 1}}
    t = R.plantilla(PICKS, {"n_alertas": 2, "estado": "revisar"}, hist, {"picks": []}, "2026-12-27")
    assert "A vs B" in t and "1 acertaron, 1 fallaron, 1 pendientes" in t and "2 alertas" in t and "garant" in t

def test_ia_no_puede_inventar_numeros():
    base = R.plantilla(PICKS, None, None, {}, "2026-12-27")
    assert R.valido(base, "Hoy hay 1 pick: A vs B, 82%. Son probabilidades, no garantías.")
    assert not R.valido(base, "Hoy hay 1 pick con 95% de acierto. No garantías.")
    assert not R.valido(base, "Hoy hay 1 pick de A vs B 82%.")  # sin aviso de riesgo

def test_si_falla_la_ia_queda_la_plantilla(tmp_path):
    (tmp_path / "data").mkdir()
    import json; json.dump(PICKS, open(tmp_path / "data" / "picks_hoy.json", "w"))
    class Rsp:
        status_code = 500
    o = R.generar(str(tmp_path), hoy="2026-12-27", clave="x", post=lambda *a, **k: Rsp())
    assert o["origen"] == "plantilla" and "A vs B" in o["texto"]

def test_ideas_validar_y_compacto():
    import ideas_gemini as I
    assert I.validar("no es json") is None and I.validar('{"a":1}') is None
    ok = I.validar('[{"titulo":"t","hipotesis":"h","como_probarla":"c"},{"x":1}]')
    assert len(ok) == 1 and ok[0]["titulo"] == "t" and ok[0]["riesgo_de_autoengano"] == ""
    c = I.compacto({"global": {"n": 1}, "por_familia": [{"grupo": "G", "n": 5, "acierto": .7, "prob_dicha": .7, "brecha": 0, "h1": {"brecha": .1}, "h2": {"brecha": .2}}], "celdas": []})
    assert c["por_familia"][0]["brecha_h1"] == .1
