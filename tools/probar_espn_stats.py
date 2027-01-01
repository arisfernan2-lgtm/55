"""Sonda de solo lectura: qué estadisticas de equipo y jugador publica ESPN en un partido terminado."""
import sys, datetime as dt, json
sys.path.insert(0, ".")
from espn.espn_futbol import _get, LIGAS
B = "https://site.api.espn.com/apis/site/v2/sports/soccer/%s/"
nombres_eq, nombres_j, n = {}, {}, 0
for liga in ("eng.1", "esp.1", "ger.1", "ita.1"):
    for d in range(1, 8):
        f = (dt.date.today() - dt.timedelta(days=d)).strftime("%Y%m%d")
        sb = _get(B % liga + "scoreboard?dates=" + f) or {}
        for ev in sb.get("events", [])[:2]:
            r = _get(B % liga + "summary?event=" + str(ev["id"])) or {}
            for t in (r.get("boxscore") or {}).get("teams", []):
                for s in t.get("statistics", []):
                    nombres_eq[s["name"]] = s.get("displayValue")
            for ro in r.get("rosters", []):
                for p in (ro.get("roster") or [])[:14]:
                    for s in p.get("stats", []):
                        nombres_j[s["name"]] = s.get("displayValue")
            n += 1
        if n >= 8: break
    if n >= 8: break
print("partidos revisados:", n)
print("EQUIPO:", json.dumps(nombres_eq, ensure_ascii=False))
print("JUGADOR:", json.dumps(nombres_j, ensure_ascii=False))
