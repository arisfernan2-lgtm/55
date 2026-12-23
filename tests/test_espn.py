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
    f = E.resumen_jugadores(P)
    assert len(f) == 1 and f[0][0] == "X" and f[0][3] == [3, 3, 3]
    assert E.resumen_jugadores(P[:2]) == []
