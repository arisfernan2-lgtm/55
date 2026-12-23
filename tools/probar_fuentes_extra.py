"""Sonda de solo lectura: ESPN futbol (resumen de partido con stats por jugador) y API Fantasy Premier League."""
import json, requests, datetime as dt
UA = {"User-Agent": "Mozilla/5.0"}
def get(u):
    try:
        r = requests.get(u, headers=UA, timeout=30); print("RESULTADO http", r.status_code, u[:90]); return r.json() if r.ok else None
    except Exception as e:
        print("RESULTADO error", u[:90], type(e).__name__, str(e)[:80]); return None
ayer = (dt.date.today() - dt.timedelta(days=3))
for lg in ("eng.1", "esp.2", "por.1", "tur.1", "gre.1", "fra.2"):
    for k in range(0, 10):
        d = (dt.date.today() - dt.timedelta(days=k)).strftime("%Y%m%d")
        j = get(f"https://site.api.espn.com/apis/site/v2/sports/soccer/{lg}/scoreboard?dates={d}")
        ev = [e for e in (j or {}).get("events", []) if e["status"]["type"].get("completed")]
        if ev: break
    print("RESULTADO liga", lg, "fecha", d, "finalizados", len(ev))
    if lg == "eng.1" and ev:
        s = get(f"https://site.api.espn.com/apis/site/v2/sports/soccer/{lg}/summary?event={ev[0]['id']}")
        if s:
            bt = s.get("boxscore", {}).get("teams", [])
            print("RESULTADO team stats:", [(x["name"], x["displayValue"]) for x in bt[0].get("statistics", [])] if bt else None)
            ro = s.get("rosters", [])
            if ro:
                p = (ro[0].get("roster") or [{}])[0]
                print("RESULTADO jugador:", p.get("athlete", {}).get("displayName"), [(x["name"], x["displayValue"]) for x in p.get("stats", [])])
f = get("https://fantasy.premierleague.com/api/bootstrap-static/")
if f:
    el = f["elements"]; print("RESULTADO FPL jugadores", len(el), "campos:", [k for k in el[0] if "expected" in k or k in ("minutes", "goals_scored", "yellow_cards", "shots")])
    print("RESULTADO FPL ejemplo", {k: el[0][k] for k in ("web_name", "minutes", "expected_goals", "expected_assists")})
