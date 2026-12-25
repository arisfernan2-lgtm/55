import sys, pathlib, datetime as dt
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "nba"))
import jugadores as J

def _p(i, f, vals, eq="A", riv="B", mi=30):
    return {"id": str(i), "f": f, "h": eq, "a": riv, "j": [["X", "h", 1, mi, vals, 5, 5, 1, 0, 0, 1]]}

def test_parse_resumen_ignora_dnp():
    s = {"boxscore": {"players": [{"team": {"displayName": "A"}, "statistics": [{"keys": ["minutes", "points", "rebounds", "assists", "threePointFieldGoalsMade-threePointFieldGoalsAttempted", "steals", "blocks", "turnovers"],
         "athletes": [{"athlete": {"displayName": "X"}, "starter": True, "stats": ["30", "20", "5", "4", "3-7", "1", "0", "2"]},
                      {"athlete": {"displayName": "Y"}, "didNotPlay": True, "stats": []}]}]}]}}
    r = J.parse_resumen({"id": "1", "fecha": "2026-12-20T00:00Z", "local": "A", "visita": "B"}, s)
    assert [j[0] for j in r["j"]] == ["X"] and r["j"][0][4] == 20 and r["j"][0][7] == 3

def test_racha_backtest_y_cierre():
    P = [_p(i, f"2026-11-{i:02d}", 25 if i % 2 else 10) for i in range(1, 12)] + [_p(i, f"2026-12-{i-10:02d}", 30) for i in range(12, 22)]
    ser = J.series(P); filas = ser[("X", "A")]
    assert J.cumple_racha([f["pts"] for f in filas], [f["min"] for f in filas]) is not None
    assert J.cumple_racha([10] * 12, [30] * 12) is None
    c = J.candidatos(ser, {"A": ("e9", "2026-12-25", "B @ A")})
    assert any(x["met"] == "pts" for x in c)
    J.cerrar(c, [{"id": "e9", "j": [["X", "h", 1, 30, 40, 5, 5, 1, 0, 0, 1]]}])
    assert [x["r"] for x in c if x["met"] == "pts"] == [1]
    assert J.backtest(ser)[0]["base_n"] > 0
