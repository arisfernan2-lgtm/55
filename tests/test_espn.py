import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "espn"))
import espn_futbol as E

def _st(**k):
    return [{"name": a, "displayValue": str(b)} for a, b in k.items()]

def _partido(i, fecha="2026-12-20"):
    ev = {"id": i, "date": fecha + "T15:00Z", "competitions": [{"competitors": [
        {"homeAway": "home", "score": "2", "team": {"displayName": "A"}}, {"homeAway": "away", "score": "1", "team": {"displayName": "B"}}]}]}
    res = {"boxscore": {"teams": [{"homeAway": "home", "statistics": _st(totalShots=10, shotsOnTarget=4, foulsCommitted=11)}, {"homeAway": "away", "statistics": _st(totalShots=5)}]},
           "rosters": [{"homeAway": "home", "roster": [
               {"starter": True, "athlete": {"displayName": "X"}, "stats": _st(appearances=1, totalShots=3, shotsOnTarget=1, foulsCommitted=2)},
               {"starter": False, "athlete": {"displayName": "Y"}, "stats": _st(appearances=0)}]}]}
    return E.partido_compacto("eng.1", ev, res)

def test_partido_compacto_ignora_suplentes_sin_minutos():
    r = _partido(1)
    assert r["eq"]["h"]["sot"] == 4 and r["gh"] == 2
    assert [j[0] for j in r["j"]] == ["X"]

def test_resumen_pide_minimo_de_partidos_y_guarda_ultimos():
    P = [_partido(i, f"2026-12-{10+i:02d}") for i in range(1, 4)]
    f, eqs = E.resumen_jugadores(P)
    assert len(f) == 1 and f[0][0] == "X" and f[0][3] == [3, 3, 3]
    assert E.resumen_jugadores(P[:2])[0] == []
    assert f[0][10] == ['12-11', '12-12', '12-13'] and eqs[f[0][11][0]] == 'B'

def test_observacion_candidatos_y_cierre():
    import observacion as O
    fila = ["X", "A", "L", [3] * 10, [1] * 10, [2] * 10, [0] * 10, [0] * 10, [0] * 10, [1] * 10]
    c = O.candidatos([fila], {"A": ("e1", "2026-12-23", "A vs B", "L")})
    assert {x["met"] for x in c} == {"sh", "sot", "fc"} and all(x["k10"] == "10/10" for x in c)
    assert O.candidatos([fila[:9] + [[1, 1, 1, 0, 0, 0, 0, 0, 0, 0]]], {"A": ("e1", "d", "p", "l")}) == []
    P = [{"id": "e1", "j": [["X", "h", 1, 1, 1, 3, 0, 0, 0, 0, 0]]}]
    O.cerrar(c, P)
    assert {x["met"]: x["r"] for x in c} == {"sh": 0, "sot": 1, "fc": 1}
    c2 = O.candidatos([fila], {"A": ("e2", "d", "p", "l")}); O.cerrar(c2, P + [{"id": "e2", "j": []}])
    assert all(x["r"] == "nj" for x in c2)


def test_fuera_juego_construir(tmp_path):
    import sys, json, random, importlib.util
    sp = importlib.util.spec_from_file_location("fuera_juego", "espn/fuera_juego.py"); F = importlib.util.module_from_spec(sp); sp.loader.exec_module(F)
    random.seed(0); P = []
    for i in range(400):
        h, a = "E%d" % (i % 8), "E%d" % ((i * 3 + 1) % 8)
        if h == a: continue
        P.append({"id": str(i), "l": "eng.1", "f": "2026-%02d-%02d" % (1 + i // 28, 1 + i % 28), "h": h, "a": a, "eq": {"h": {"of": random.randint(0, 4)}, "a": {"of": random.randint(0, 4)}}})
    r = tmp_path / "e.json"; json.dump({"partidos": P}, open(r, "w"))
    o = F.construir(str(r)); assert o and o["n"] > 100 and 0.3 <= o["slope"] <= 1.2 and o["equipos"]["E0"][3] == 10


def test_tendencias_construir(tmp_path):
    import json, importlib.util
    sp = importlib.util.spec_from_file_location("tendencias", "espn/tendencias.py"); T = importlib.util.module_from_spec(sp); sp.loader.exec_module(T)
    P = [{"id": str(i), "l": "eng.1", "f": "2026-%02d-%02d" % (1 + i // 28, 1 + i % 28), "h": "A%d" % (i % 6), "a": "A%d" % ((i + 1 + i % 4) % 6), "gh": i % 3, "ga": 1,
          "eq": {"h": {"co": 6 + i % 3, "sot": 3, "sh": 10, "fc": 10, "yc": 2, "of": 2}, "a": {"co": 4, "sot": 2, "sh": 8, "fc": 11, "yc": 2, "of": 1}}} for i in range(300) if i % 6 != (i + 1 + i % 4) % 6]
    r = tmp_path / "e.json"; json.dump({"partidos": P}, open(r, "w"))
    o = T.construir(str(r), max_base=1.0); assert o["N"] == 10 and isinstance(o["filas"], list) and "backtest" in o
    assert T._mejor([5] * 10, .9)[0][0] in ("Más de", "Menos de")
